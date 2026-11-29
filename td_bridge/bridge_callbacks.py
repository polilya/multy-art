# Claude bridge: runs Python sent from Claude Code over localhost and returns printed output.
import io
import traceback
import contextlib

TOKEN = '__TOKEN__'

def onHTTPRequest(webServerDAT, request, response):
	body = request.get('data', b'')
	if isinstance(body, bytes):
		body = body.decode('utf-8', 'replace')
	first, _, code = body.partition('\n')
	if first.strip() != '#token:' + TOKEN:
		response['statusCode'] = 403
		response['statusReason'] = 'Forbidden'
		response['data'] = 'bad token'
		return response

	out = io.StringIO()
	g = dict(globals())
	try:
		with contextlib.redirect_stdout(out):
			exec(code, g)
	except Exception:
		out.write(traceback.format_exc())

	response['statusCode'] = 200
	response['statusReason'] = 'OK'
	response['data'] = out.getvalue() or 'ok'
	return response

def onServerStart(webServerDAT):
	return

def onServerStop(webServerDAT):
	return
