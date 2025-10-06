from morb_fetch import MMESSDownloader

downloader = MMESSDownloader()
print("Available versions:", downloader.list_available_versions())
downloader.retrieve_version("3.1")
