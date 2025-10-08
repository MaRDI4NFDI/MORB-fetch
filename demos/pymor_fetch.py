from morb_fetch import PyMORDownloader

downloader = PyMORDownloader()
print("Available versions:", downloader.list_available_versions())
downloader.retrieve_version("2025.1.2")
