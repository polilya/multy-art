# Run once per project inside TouchDesigner's Textport (Alt+T), as one line:
# exec(open('/Users/polilya/Desktop/multy art/td_bridge/setup_bridge.py').read())
import os

BRIDGE_DIR = '/Users/polilya/Desktop/multy art/td_bridge'
PORT = 9980

token = open(os.path.join(BRIDGE_DIR, '.token')).read().strip()
code = open(os.path.join(BRIDGE_DIR, 'bridge_callbacks.py')).read().replace('__TOKEN__', token)

for path in ('/claude_bridge', '/project1/claude_bridge'):
	if op(path):
		op(path).destroy()

try:
	bridge = op('/').create(baseCOMP, 'claude_bridge')
except Exception:
	bridge = op('/project1').create(baseCOMP, 'claude_bridge')

cb = bridge.create(textDAT, 'callbacks')
cb.text = code
server = bridge.create(webserverDAT, 'server')
server.par.callbacks = cb
server.par.port = PORT
server.par.active = True
print('Claude bridge ready:', bridge.path, 'port', PORT)
