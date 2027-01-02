"""Web Client DAT callbacks of the TDXFam studio. Everything is handled in StudioExt."""


def onConnect(dat, id):
	return


def onDisconnect(dat, id):
	parent().ext.StudioExt.endRequest(id)


def onResponse(dat, statusCode, headerDict, data, id):
	parent().ext.StudioExt.receiveResponse(statusCode, headerDict, data, id)


def onError(dat, id, url, error):
	parent().ext.StudioExt.endRequest(id, str(error))
