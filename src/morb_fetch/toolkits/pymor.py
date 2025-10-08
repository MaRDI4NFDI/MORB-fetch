import pooch
import logging
from typing import ClassVar
from pathlib import Path
import shutil
from morb_fetch.toolkits.toolkit import ZenodoToolkitDownloader
from morb_fetch.config import get_config

logger = logging.getLogger("morb_fetch")
pooch_logger = pooch.get_logger()
pooch_logger.setLevel("WARNING")

class PyMORDownloader(ZenodoToolkitDownloader):
    name = "pymor"
    registry = {
        "2025.1.2": "doi:10.5281/zenodo.17092784",
        "2025.1.1": "doi:10.5281/zenodo.17058584",
        "2024.2.0": "doi:10.5281/zenodo.14536112",
        "2024.1.1": "doi:10.5281/zenodo.13350522",
        "2024.1.0": "doi:10.5281/zenodo.12692686"
    }
    download_path = get_config().pymor_path
    zenodo_filename: ClassVar[str] = "pymor/pymor"

    @classmethod
    def retrieve_version(cls, version: str) -> str:
        """
        Retrieve a specific version of Toolkit
        """
        # assert that version is valid
        available_versions = cls.list_available_versions()
        if version not in available_versions:
            raise ValueError(f"Version {version} not found. Available versions: {available_versions}")

        # metadata
        doi = cls.registry[version]
        if not (cls.download_path / f"{cls.name}-{version}.zip").exists():
            zip_filename = f"{cls.zenodo_filename}-{version}.zip"

            # build downloader from doi
            downloader = pooch.create(
                base_url=doi,
                path=cls.download_path,
                registry=None,
            )
            downloader.load_registry_from_doi()

            # fetch file
            _unzipped_files = downloader.fetch(
                fname=zip_filename,
                processor=pooch.Unzip(extract_dir='.'),
                progressbar=True,
            )
            _zip_file = Path(_unzipped_files[0])
            _unzipped_dir = Path(_unzipped_files[1]).parent
            _dest_dir = cls.download_path / f"{cls.name}-{version}"

            if _unzipped_dir.exists():
                shutil.move(str(_zip_file), str(cls.download_path))
                shutil.move(str(_unzipped_dir), str(_dest_dir))
                shutil.rmtree(cls.download_path / "pymor")

        unzip_path = cls.download_path / f"{cls.name}-{version}"
        logger.info(f"{cls.name}-{version} downloaded at {unzip_path}")

        return str(unzip_path)
