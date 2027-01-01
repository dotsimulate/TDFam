"""
GitHub Remote Extension for OpFamRegistry

Handles communication with the GitHub API to check for releases
and download updates.
"""

import json
import re
import requests


API = 'https://api.github.com/'
HEADERS = {'Accept': 'application/vnd.github+json', 'User-Agent': 'TDXFam-registry'}  # GitHub refuses requests without a User-Agent


class githubRemote:
	"""
	Handles GitHub API interactions for checking releases and downloading files.
	"""

	def __init__(self, ownerComp):
		self.ownerComp = ownerComp
		self._log = None
		self.Page = ''
		self.FileUrl = ''
		self._asked = None

	@property
	def log(self):
		"""Lazy-load logger to avoid issues during initialization."""
		if self._log is None:
			logger = self.ownerComp.op("logger")
			if logger and hasattr(logger, 'Log'):
				self._log = logger.Log
			else:
				self._log = lambda *args: debug(*args)
		return self._log

	def checkResponse(self, response: requests.Response):
		"""
		Validate and parse a requests Response object.

		Args:
			response: The requests Response object

		Returns:
			Parsed JSON data from response

		Raises:
			Exception: If response is not OK or empty
		"""
		if not response.ok:
			self.log("GitHub API error:", response.url, response.status_code, response.reason)
			raise Exception(f"GitHub API error: {response.status_code} {response.reason}")

		responseData = response.json()
		if not responseData:
			self.log("GitHub returned empty response!", response.url)
			raise Exception("Empty response from GitHub API")

		return responseData

	@property
	def endpoint(self):
		# The ID of a repository stays the same when it is renamed or moved
		repository = str(self.ownerComp.par.Repository.eval()).strip()
		if repository.isdigit():
			return f"{API}repositories/{repository}"
		match = re.search(r"github\.com/([\w.-]+)/([\w.-]+)", repository)
		if not match:
			raise ValueError(f"Invalid GitHub repository: {repository}")
		return f"{API}repos/{match.group(1)}/{match.group(2)}"

	@property
	def fileRegex(self):
		"""Regex pattern to match release asset files."""
		return self.ownerComp.par.Fileregex.eval()

	def searchFile(self, releaseDict: dict):
		"""
		Search for a matching file in a release's assets.

		Args:
			releaseDict: GitHub release data dictionary

		Returns:
			str: Download URL for the matching asset

		Raises:
			Exception: If no matching file found
		"""
		assets = releaseDict.get("assets", [])
		for assetElement in assets:
			if re.match(self.fileRegex, assetElement["name"]):
				return assetElement["browser_download_url"]
		raise Exception(f"Could not find file matching regex: {self.fileRegex}")

	def getAndRaise(self, url):
		"""
		Make a GET request and raise on error.

		Args:
			url: URL to fetch

		Returns:
			requests.Response object
		"""
		response = requests.get(url.strip())
		response.raise_for_status()
		return response

	def fetchLatest(self):
		"""
		Fetch the download URL for the latest release.

		Returns:
			str: Download URL for the latest release asset
		"""
		response = self.getAndRaise(f"{self.endpoint}/releases/latest")
		return self.searchFile(self.checkResponse(response))

	@property
	def tagRegex(self):
		"""Regex pattern to match release tags."""
		return self.ownerComp.par.Tagregex.eval()

	def fetchByTag(self):
		"""
		Fetch the download URL for a release matching the tag regex.

		Returns:
			str: Download URL for the matching release asset

		Raises:
			Exception: If no matching tag found
		"""
		search_depth = self.ownerComp.par.Searchdepth.eval()
		response = self.getAndRaise(f"{self.endpoint}/releases?per_page={search_depth}")

		for releaseDict in self.checkResponse(response):
			if re.match(self.tagRegex, releaseDict["name"]):
				return self.searchFile(releaseDict)

		raise Exception(f"Could not find release matching tag regex: {self.tagRegex}")

	def FetchReleaseNotes(self):
		"""
		Fetch the release notes (body) for a release based on current Mode.

		Returns:
			str: Markdown release notes, or empty string if none
		"""
		mode = self.ownerComp.par.Mode.eval()

		if mode == "Latest":
			response = self.getAndRaise(f"{self.endpoint}/releases/latest")
			return self.checkResponse(response).get("body", "") or ""

		if mode == "Search Tag":
			search_depth = self.ownerComp.par.Searchdepth.eval()
			response = self.getAndRaise(f"{self.endpoint}/releases?per_page={search_depth}")
			for releaseDict in self.checkResponse(response):
				if re.match(self.tagRegex, releaseDict["name"]):
					return releaseDict.get("body", "") or ""
			raise Exception(f"Could not find release matching tag regex: {self.tagRegex}")

		raise Exception(f"Invalid Mode selected: {mode}")

	def ExternalData(self):
		"""
		Main entry point for fetching release data based on mode.

		Returns:
			str: Download URL for the release asset
		"""
		mode = self.ownerComp.par.Mode.eval()
		if mode == "Latest":
			return self.fetchLatest()
		if mode == "Search Tag":
			return self.fetchByTag()
		raise Exception(f"Invalid Mode selected: {mode}")

	def PollLatestTag(self):
		"""Trigger an async check for the latest release tag."""
		webclient = self.ownerComp.op('webclient1')
		if webclient:
			self._asked = webclient.request(f"{self.endpoint}/releases/latest", 'GET', header=HEADERS)

	def OnCheckResponse(self, status, data, connection):
		code = int(status.get('code', 0))
		# The Web Client DAT follows redirects by itself
		if connection != self._asked or 300 < code < 400:
			return
		self._asked = None
		tag = None
		try:
			if code != 200:
				raise ValueError(f"GitHub answered {code}")
			release = json.loads(bytes(data).decode('utf-8'))
			self.Page = str(release['html_url']).split('/releases/')[0]
			self.FileUrl = self.searchFile(release)
			tag = str(release['tag_name'])
		except Exception as e:
			self.log("No update found:", e)
		self._tell(tag)

	def OnCheckEnded(self, connection):
		if connection == self._asked:
			self._asked = None
			self._tell(None)

	def _tell(self, tag):
		if hasattr(parent, 'Updater') and hasattr(parent.Updater, 'OnPolledLatestTag'):
			parent.Updater.OnPolledLatestTag(tag, self.Page)
