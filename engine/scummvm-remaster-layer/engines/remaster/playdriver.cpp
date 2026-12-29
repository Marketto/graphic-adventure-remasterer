/* ScummVM - Graphic Adventure Engine
 *
 * ScummVM is the legal property of its developers, whose names
 * are too numerous to list here. Please refer to the COPYRIGHT
 * file distributed with this source distribution.
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program.  If not, see <http://www.gnu.org/licenses/>.
 *
 */

#define FORBIDDEN_SYMBOL_EXCEPTION_getenv

#include "common/file.h"
#include "common/fs.h"
#include "common/system.h"
#include "common/textconsole.h"
#include "common/tokenizer.h"
#include "graphics/paletteman.h"
#include "graphics/surface.h"
#include "image/png.h"

#include "remaster/layer.h"
#include "remaster/playdriver.h"

namespace Remaster {

// a real hand presses the button some moments after the mouse has stopped, and keeps it down for a while
static const int kBeforePress = 3;
static const int kAfterPress = 3;

PlayDriver *PlayDriver::create(Host *host, int screenW, int screenH) {
	const char *path = getenv("REMASTER_PLAY");
	if (path && *path)
		return new PlayDriver(host, path, screenW, screenH);
	delete host;
	return nullptr;
}

PlayDriver::PlayDriver(Host *host, const Common::String &path, int screenW, int screenH) :
		_host(host), _path(path), _w(screenW), _h(screenH) {
}

PlayDriver::~PlayDriver() {
	delete _host;
}

uint32 PlayDriver::hurry(uint32 ms) {
	static int speed = 0;
	if (!speed) {
		const char *s = getenv("REMASTER_PLAY_SPEED");
		speed = s ? CLIP(atoi(s), 1, 50) : 1;
	}
	return ms / speed;
}

// only the complete lines: the last one may still be on its way
void PlayDriver::readMore() {
	Common::SeekableReadStream *f = Common::FSNode(Common::Path(_path, '/')).createReadStream();
	if (!f)
		return;
	if (f->size() > _offset && f->seek(_offset)) {
		Common::String s;
		for (int64 left = f->size() - _offset; left > 0; left--) {
			const char c = (char)f->readByte();
			if (c != '\n') {
				s += c;
				continue;
			}
			_offset += s.size() + 1;
			s.trim();
			if (!s.empty())
				_lines.push_back(s);
			s.clear();
		}
	}
	delete f;
}

void PlayDriver::mouse(Common::EventType type, int x, int y) {
	Common::Event e;
	e.type = type;
	e.mouse = Common::Point(x, y);
	Layer *layer = _host->layer();
	if (layer) {	// the event as the backend sends it, in the larger window; the Layer brings it back
		const int k = layer->scale();
		e.mouse.x = (g_system->getWidth() - _w * k) / 2 + x * k + k / 2;
		e.mouse.y = (2 * y + 1) * g_system->getHeight() / (2 * _h);
	}
	if (type == Common::EVENT_MOUSEMOVE) {
		if (layer)
			layer->warpMouse(x, y);
		else
			g_system->warpMouse(x, y);
	}
	g_system->getEventManager()->pushEvent(e);
}

void PlayDriver::key(const Common::String &name) {
	Common::KeyState k((Common::KeyCode)name[0], name[0]);
	if (name == "enter")
		k = Common::KeyState(Common::KEYCODE_RETURN, Common::ASCII_RETURN);
	else if (name == "esc")
		k = Common::KeyState(Common::KEYCODE_ESCAPE, Common::ASCII_ESCAPE);
	else if (name.size() > 1 && name[0] == 'f')
		k = Common::KeyState((Common::KeyCode)(Common::KEYCODE_F1 + atoi(name.c_str() + 1) - 1));
	Common::Event e;
	e.kbd = k;
	e.type = Common::EVENT_KEYDOWN;
	g_system->getEventManager()->pushEvent(e);
	e.type = Common::EVENT_KEYUP;
	g_system->getEventManager()->pushEvent(e);
}

void PlayDriver::shot(const Common::String &file) {
	Graphics::Surface *s = g_system->lockScreen();
	Common::DumpFile out;
	if (s && out.open(Common::Path(file, '/'), true)) {
		if (s->format.bytesPerPixel == 1) {
			byte pal[768];
			g_system->getPaletteManager()->grabPalette(pal, 0, 256);
			Image::writePNG(out, *s, pal);
		} else {
			Image::writePNG(out, *s);
		}
	}
	g_system->unlockScreen();
}

void PlayDriver::step() {
	if (_wait > 0) {
		_wait--;
		return;
	}
	if (_lines.empty())
		readMore();
	while (!_lines.empty()) {
		const Common::String line = _lines.front();
		_lines.pop_front();
		Common::StringArray w = Common::StringTokenizer(line, " ").split();
		if (w.empty())
			continue;
		const Common::String c = w[0];
		const Common::Point here = _host->mouse();
		const int x = w.size() > 2 ? atoi(w[1].c_str()) : here.x, y = w.size() > 2 ? atoi(w[2].c_str()) : here.y;
		if (c == "wait") {
			_wait = w.size() > 1 ? atoi(w[1].c_str()) : 1;
			return;
		} else if (c == "move") {
			mouse(Common::EVENT_MOUSEMOVE, x, y);
			return;
		} else if (c == "click" || c == "rclick") {
			mouse(Common::EVENT_MOUSEMOVE, x, y);
			if (c == "rclick")
				mouse(Common::EVENT_RBUTTONDOWN, x, y);
			_lines.push_front(Common::String::format("%s %d %d", c == "click" ? "press" : "rup", x, y));
			_wait = kBeforePress;
			return;
		} else if (c == "press") {
			mouse(Common::EVENT_LBUTTONDOWN, x, y);
			mouse(Common::EVENT_LBUTTONUP, x, y);
			_wait = kAfterPress;
			return;
		} else if (c == "rdown") {
			mouse(Common::EVENT_MOUSEMOVE, x, y);
			mouse(Common::EVENT_RBUTTONDOWN, x, y);
			_wait = 2;
			return;
		} else if (c == "rup") {
			mouse(Common::EVENT_RBUTTONUP, x, y);
			_wait = 2;
			return;
		} else if (c == "key" && w.size() > 1) {
			key(w[1]);
			_wait = 2;
			return;
		} else if (c == "shot" && w.size() > 1) {
			shot(line.substr(5));
		} else if (c == "snap") {
			debug("PLAY SNAP |%s", _host->state().c_str());
		} else if (c == "quit") {
			_host->quit();
			return;
		} else {
			debug("PLAY ANSWER %s", _host->answer(w).c_str());
		}
	}
}

} // End of namespace Remaster
