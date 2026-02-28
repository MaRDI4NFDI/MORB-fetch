from typing import Any
from urllib.parse import urljoin
from pathlib import Path
import json
import polars as pl
import pooch
import requests
import logging

logger = logging.getLogger("morb_fetch")

from morb_fetch.config import Settings, get_config

pooch_logger = pooch.get_logger()
pooch_logger.setLevel(logging.ERROR)

class Database:
    """
    A class to represent the examples database.
    It loads the examples from a CSV file and provides a method to fetch
    a specific example by name and identifier.
    """

    def __init__(self, config: Settings | None = None):
        """
        Load the examples from the database.

        Args:
            config (Settings, optional): The configuration settings. Defaults to None.
        """
        if config is None:
            config = get_config()

        # Cache directory for downloaded files
        self.cache_dir: Path = (config.cache).expanduser().resolve(strict=False) / "data"
        ## Create directory if it doesn't exist
        if not self.cache_dir.exists():
            logger.info(f"Creating examples cache directory: {self.cache_dir}")
            self.cache_dir.mkdir(parents=True)

        index_source = str(config.index_source).lower()
        if index_source == "sparql":
            self.filepath = self.cache_dir / "examples.sparql.json"
            self.data = self._load_from_sparql(config)
        elif index_source == "csv":
            self.data = self._load_from_csv(config)
        else:
            raise ValueError("index_source must be either 'csv' or 'sparql'")
        self.data = self._filter_required_fields(self.data, config)
        logger.info(
            f"Loaded example database: {str(self.filepath)}"
        )

    def _filter_required_fields(self, data: pl.DataFrame, config: Settings) -> pl.DataFrame:
        required_fields = tuple(config.index_required_fields or ())
        if not required_fields:
            return data

        missing_columns = [field for field in required_fields if field not in data.columns]
        if missing_columns:
            raise ValueError(
                f"index_required_fields contains unknown columns: {missing_columns}"
            )

        before = data.height
        exprs = [
            pl.col(field).cast(pl.Utf8).fill_null("").str.strip_chars().ne("")
            for field in required_fields
        ]
        filtered = data.filter(pl.all_horizontal(exprs))
        dropped = before - filtered.height
        if dropped > 0:
            logger.info(
                f"Filtered out {dropped} benchmarks missing required fields: {required_fields}"
            )
        return filtered

    def _load_from_csv(self, config: Settings) -> pl.DataFrame:
        fileurl = urljoin(str(config.serverurl), config.indexfile)
        self.filepath = self.cache_dir / config.indexfile
        try:
            return pl.read_csv(
                self.filepath, infer_schema=False, missing_utf8_is_empty_string=True
            )
        except FileNotFoundError:
            logger.info(
                f"Database {self.filepath} not found. Trying to fetch from server..."
            )
            self.filepath = pooch.retrieve(
                url=fileurl,
                known_hash=config.indexfilehash,
                path=self.cache_dir,
                fname=config.indexfile,
                progressbar=True,
            )
            return pl.read_csv(
                self.filepath, infer_schema=False, missing_utf8_is_empty_string=True
            )

    def _load_from_sparql(self, config: Settings) -> pl.DataFrame:
        # Keep schema compatible with CSV-based metadata.
        csv_columns = [
            "id",
            "MORWikiPageName",
            "category",
            "MORWikiLink",
            "paperSource",
            "benchmarkCreator",
            "dataCreator",
            "nStates",
            "nInputs",
            "nOutputs",
            "dataSource",
            "sourceFilename",
            "comments",
            "components",
            "nParameters",
            "systemClass",
            "isDAE",
            "daeDiffIndex",
            "isSquare",
            "isStateSpaceSymm",
            "isSysSymm",
            "isPassive",
            "isContractive",
            "isStable",
            "nUnstabPoles",
            "isASymm",
            "isACholAble",
            "isASparse",
            "nnzA",
            "condA",
            "isESymm",
            "isECholAble",
            "isESparse",
            "nnzE",
            "condE",
            "isMSymm",
            "isMCholAble",
            "isMSparse",
            "nnzM",
            "condM",
            "isKSymm",
            "isKCholAble",
            "isKSparse",
            "nnzK",
            "condK",
            "license",
            "dataEditor",
            "zenodoLink",
            "sourceFilehash",
            "sourceFilesize",
        ]
        bm_columns = [col for col in csv_columns if col != "id"]

        var_defs = []
        for col in bm_columns:
            var_raw = f"{col}_raw"
            var_defs.append(
                f"OPTIONAL {{ ?s m:bm_{col} ?{var_raw} . }}\n"
            )

        sample_defs = []
        for col in bm_columns:
            var_raw = f"{col}_raw"
            sample_defs.append(f"(SAMPLE(?{var_raw}) AS ?{col})")

        sparql_query = (
            "PREFIX m: <https://mardi4nfdi.de/mathalgodb/0.1#>\n"
            "SELECT ?id "
            + " ".join(f"?{col}" for col in bm_columns)
            + " WHERE {\n"
            "  {\n"
            "    SELECT ?id "
            + " ".join(sample_defs)
            + " WHERE {\n"
            "      ?s a m:benchmark .\n"
            "      BIND(STRAFTER(STR(?s), \"#\") AS ?id)\n"
            + "".join(f"      {defn}" for defn in var_defs)
            + "    }\n"
            "    GROUP BY ?id\n"
            "  }\n"
            "}\n"
            "ORDER BY ?id"
        )

        response = requests.post(
            str(config.sparql_endpoint),
            data=sparql_query.encode("utf-8"),
            headers={
                "Content-Type": "application/sparql-query",
                "Accept": "application/sparql-results+json",
            },
            timeout=int(config.sparql_timeout),
        )
        response.raise_for_status()
        payload = response.json()

        # Cache raw response for offline inspection/debugging.
        self.filepath.write_text(json.dumps(payload, indent=2), encoding="utf-8")

        rows: list[dict[str, str]] = []
        for binding in payload["results"]["bindings"]:
            row: dict[str, str] = {}
            for col in csv_columns:
                value = binding.get(col, {}).get("value", "")
                row[col] = value
            rows.append(row)

        # Build DataFrame with stable column order even when rows are empty.
        if rows:
            return pl.DataFrame(rows).select(csv_columns)
        return pl.DataFrame(schema={col: pl.Utf8 for col in csv_columns})

    def list_ids(self):
        """
        List all example identifiers.

        Returns:
            list[str]: The list of example identifiers.
        """
        return self.data["id"].to_list()

    def lookup(self, id: str) -> dict[str, Any]:
        """
        Lookup an example by its identifier.

        Args:
            id (str): The identifier of the example.

        Returns:
            dict: The example data.
        """
        example = self.data.filter(pl.col("id") == id)

        def log_lookup(id, found):
            status = "found." if found else "not found."
            logger.info(f"Lookup ID [yellow]{id}[/yellow]: {status}")

        if example.is_empty():
            log_lookup(id, False)
            raise ValueError("ID not found!")
        else:
            log_lookup(id, True)
            return example.to_dicts()[0]


# Singleton pattern for global access
_database: Database | None = None
_config: Settings | None = None

def get_database() -> Database:
    """
    Get the global database instance.

    Returns:
        Database: The global database instance.
    """
    global _database, _config
    if _config is None:
        _config = get_config()
    if _database is None:
        _database = Database(_config)

    return _database
