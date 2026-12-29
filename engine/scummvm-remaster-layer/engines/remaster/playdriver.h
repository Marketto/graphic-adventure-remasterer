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

#ifndef REMASTER_PLAYDRIVER_H
#define REMASTER_PLAYDRIVER_H

#include "common/events.h"
#include "common/list.h"
#include "common/str.h"
#include "common/str-array.h"

namespace Remaster {

class Layer;

/**
 * Lets a program outside ScummVM play the game as a person does: it reads commands from a file that grows
 * (REMASTER_PLAY=<file>), moves the mouse, and answers on the log. Nothing in the game is changed from outside: the
 * engine only tells what a player could see or know. Asleep without the variable; never ship a release that needs it.
 *
 *   move <x> <y> | click <x> <y> | rclick <x> <y> | rdown [<x> <y>] | rup [<x> <y>] | key <letter|enter|esc|f1..f12>
 *   wait <polls>             of the engine's input
 *   shot <file.png>          the screen as it is drawn
 *   snap                     "PLAY SNAP |" + Host::state()
 *   <anything else>          "PLAY ANSWER " + Host::answer(): find, route, findanswer... (see Host)
 *   quit
 */
class PlayDriver {
public:
	class Host {
	public:
		virtual ~Host() {}
		/** "key=value|key=value": place, character, inventory, flags, and idle=1 when the player can act */
		virtual Common::String state() = 0;
		/** a question of the runner, already split in words; coordinates are those of the original screen */
		virtual Common::String answer(const Common::StringArray &words) = 0;
		virtual Common::Point mouse() = 0;
		virtual Layer *layer() = 0;			///< nullptr: original graphics
		virtual void quit() = 0;
	};

	/** nullptr when nobody has asked to play; the host is deleted here in any case */
	static PlayDriver *create(Host *host, int screenW, int screenH);
	~PlayDriver();

	/** call at every input poll of the engine, before it reads the events */
	void step();
	/** milliseconds the engine is about to wait, shorter when the runner is in a hurry (REMASTER_PLAY_SPEED) */
	static uint32 hurry(uint32 ms);

private:
	PlayDriver(Host *host, const Common::String &path, int screenW, int screenH);
	void readMore();
	void mouse(Common::EventType type, int x, int y);
	void key(const Common::String &name);
	void shot(const Common::String &file);

	Host *_host;
	Common::String _path;
	int _w, _h;
	int64 _offset = 0;
	int _wait = 0;
	Common::List<Common::String> _lines;
};

} // End of namespace Remaster

#endif
