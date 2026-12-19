"""Web Server DAT callbacks of the TDXFam studio. Everything is handled in StudioExt."""


def onHTTPRequest(webServerDAT, request, response):
	return parent().ext.StudioExt.servePage(request, response)


def onWebSocketOpen(webServerDAT, client, uri):
	parent().ext.StudioExt.acceptClient(client, uri)


def onWebSocketClose(webServerDAT, client):
	return


def onWebSocketReceiveText(webServerDAT, client, data):
	parent().ext.StudioExt.receive(client, data)


def onWebSocketReceiveBinary(webServerDAT, client, data):
	return


def onWebSocketReceivePing(webServerDAT, client, data):
	webServerDAT.webSocketSendPong(client, data=data)


def onWebSocketReceivePong(webServerDAT, client, data):
	return


def onServerStart(webServerDAT):
	parent().ext.StudioExt.startSession()


def onServerStop(webServerDAT):
	parent().ext.StudioExt.endSession()
