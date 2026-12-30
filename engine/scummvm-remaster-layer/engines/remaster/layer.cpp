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

#include "audio/audiostream.h"
#include "common/config-manager.h"
#include "common/debug.h"
#include "common/file.h"
#include "common/fs.h"
#include "common/language.h"
#include "common/system.h"
#include "common/textconsole.h"
#include "common/translation.h"
#include "common/ustr.h"
#include "engines/util.h"
#include "graphics/cursorman.h"

#include "engines/remaster/layer.h"

namespace Remaster {

static bool confBool(const char *key, bool def) {
	return ConfMan.hasKey(key) ? ConfMan.getBool(key) : def;
}

Layer *Layer::create(const Desc &desc) {
	if (!confBool("remaster", true))
		return nullptr;
	AssetPack *pack = new AssetPack();
	if (!pack->open()) {
		delete pack;
		return nullptr;
	}
	int scale = ConfMan.hasKey("remaster_scale") ? ConfMan.getInt("remaster_scale") : pack->scale();
	scale = CLIP(scale, 2, 4);

	Graphics::PixelFormat fmt(4, 8, 8, 8, 8, 24, 16, 8, 0);
	Common::List<Graphics::PixelFormat> formats = g_system->getSupportedFormats();
	for (Common::List<Graphics::PixelFormat>::iterator it = formats.begin(); it != formats.end(); ++it) {
		if (it->bytesPerPixel == 4) {
			fmt = *it;
			break;
		}
	}
	Layer *l = new Layer(desc, pack, scale, fmt);
	initGraphics(l->_comp->outputWidth(), l->_comp->outputHeight(), &fmt);
	if (g_system->getScreenFormat() != fmt) {
		warning("Remaster: true colour not available, using the original graphics");
		delete l;
		return nullptr;
	}
	return l;
}

/** remaster_view=W:H, e.g. 20:9 on a phone; anything that is not between 4:3 and 21:9 means 16:9 */
static float viewAspect() {
	const float kDefault = 16.0f / 9.0f, kNarrowest = 4.0f / 3.0f, kWidest = 21.0f / 9.0f;
	int w = 0, h = 0;
	if (!ConfMan.hasKey("remaster_view") || sscanf(ConfMan.get("remaster_view").c_str(), "%d:%d", &w, &h) != 2 || h <= 0)
		return kDefault;
	const float a = (float)w / h;
	if (a < kNarrowest || a > kWidest) {
		warning("Remaster: remaster_view=%d:%d not supported, using 16:9", w, h);
		return kDefault;
	}
	return a;
}

Layer::Layer(const Desc &desc, AssetPack *pack, int scale, const Graphics::PixelFormat &fmt) :
	_desc(desc), _pack(pack), _fmt(fmt) {
	_comp = new Compositor(*pack, scale, desc.screenW, desc.screenH, fmt);
	_widescreen = confBool("remaster_widescreen", true);
	_smooth = confBool("remaster_smooth", true);
	_comp->setFluid(_smooth);
	_voices = confBool("remaster_voices", true);
	_musicOn = confBool("remaster_music", true);
	_toggleKey = ConfMan.hasKey("remaster_toggle_key") ? CLIP(ConfMan.getInt("remaster_toggle_key"), 1, 12) : 8;
	memset(_pal, 0, sizeof(_pal));

	// games made for non-square pixels: stretch the rows (remaster_aspect=false keeps square pixels)
	float aspect = CLIP(desc.pixelAspect, 0.5f, 2.0f);
	_aspect = aspect != 1.0f && confBool("remaster_aspect", true);
	if (_aspect)
		_comp->setAspect(aspect);
	if (_widescreen) {
		int side = Compositor::sideExtension(desc.screenW, desc.screenH, _aspect ? aspect : 1.0f, viewAspect());
		_comp->setMaxExtension(side, side);
	}

	_lang = desc.language;
	if (_lang.empty() && ConfMan.hasKey("language"))
		_lang = Common::getLanguageCode(Common::parseLanguage(ConfMan.get("language")));
	if (ConfMan.hasKey("remaster_language"))
		_lang = ConfMan.get("remaster_language");
	if (!_lang.empty())
		_pack->loadTexts(_lang);
	_pack->setLanguage(_lang);

	if (ConfMan.hasKey("remaster_dump"))
		_dumpDir = ConfMan.get("remaster_dump");

	_comp->setClassic(confBool("remaster_classic", false));
	debug(1, "Remaster: %dx%d -> %dx%d (scale %d, aspect %d, widescreen %d, language %s)", desc.screenW, desc.screenH,
		_comp->outputWidth(), _comp->outputHeight(), scale, _aspect, _widescreen, _lang.c_str());
}

Layer::~Layer() {
	stopVoice();
	stopMusic();
	if (_textDump) {
		_textDump->finalize();
		delete _textDump;
	}
	delete _comp;
	delete _pack;
}

void Layer::setClassic(bool c) {
	_comp->setClassic(c);
	ConfMan.setBool("remaster_classic", c, ConfMan.getActiveDomainName());
	if (_bb)
		show(_scrollTo << 8);
	if (c)
		stopVoice();
	updateMusic();
}

void Layer::toggle() {
	bool c = !classic();
	setClassic(c);
	ConfMan.flushToDisk();
	g_system->displayMessageOnOSD(c ? _("Original version") : _("Remastered version"));
}

// ---------------------------------------------------------------------------

void Layer::setPalette(const byte *rgb, uint start, uint num) {
	for (uint i = start; i < start + num && i < 256; i++)
		memcpy(&_pal[i * 3], &rgb[(i - start) * 3], 3);
	_comp->setPalette(rgb, start, num);
	// CLUT8 cursors keep following the game palette in true colour mode
	CursorMan.replaceCursorPalette(rgb, start, num);
}

void Layer::setBackground(const Common::String &scene, const Graphics::Surface &bg8, const byte *rgb, int bgX, int bgY) {
	const uint32 start = g_system->getMillis();
	const uint decoded = _comp->decodedPictures();
	_scene = scene;
	_comp->setBackground(scene, bg8, rgb, bgX, bgY, _widescreen);
	_cut = true;
	// read by `rstool.py engine loading`
	debug(1, "Remaster: background %s in %u ms, %u decoded", scene.c_str(), g_system->getMillis() - start, _comp->decodedPictures() - decoded);
	if (!_dumpDir.empty() && bg8.getPixels() && !scene.empty()) {
		Common::String name = scene;
		for (uint i = 0; i < name.size(); i++)
			if (name[i] == '/' || name[i] == '\\')
				name.setChar('_', i);
		dumpRaw("bg/" + name + ".raw", (const byte *)bg8.getPixels(), bg8.w, bg8.h, bg8.pitch, 255, rgb);
	}
}

void Layer::beginScene(int bbW, int bbH) {
	_comp->beginScene(bbW, bbH);
	_ids = _comp->ids();
	_under = _comp->under();
	_idW = _comp->idPitch();
	_idH = bbH;
	_slot = 0;
}

uint32 Layer::beginSprite(const byte *pixels, int w, int h, int pitch, byte transparent) {
	if (!_dumpDir.empty() && w > 0 && h > 0 && w < 1024 && h < 1024) {
		uint32 key = frameKey(pixels, w, h, pitch);
		if (!_dumped.contains(key)) {
			_dumped[key] = true;
			dumpRaw("spr/" + keyToString(key) + ".raw", pixels, w, h, pitch, transparent, _pal);
		}
	}
	_slot = _comp->spriteSlot(pixels, w, h, pitch, transparent);
	_spriteW = w;
	_spriteH = h;
	return _slot;
}

void Layer::placeSprite(const void *actor, int x, int y, int depth) {
	_comp->placeActor(actor, _slot, x, y, depth);
	// what crosses the border of the original picture (rstool widescreen paths): the side areas have to leave it room
	if (_slot && (x < 0 || x + _spriteW > _desc.screenW))
		debug(5, "Remaster: placed %s %p %d %d %d %d", _scene.c_str(), actor, x, y, _spriteW, _spriteH);
}

void Layer::clearArea(int x, int y, int w, int h) {
	_comp->clearIds(Common::Rect(x, y, x + w, y + h));
}

int Layer::font(const Common::String &name) {
	return _comp->loadFont(name);
}

bool Layer::addText(int f, int x, int y, const Common::String &s, byte color, byte outline, int boxW) {
	if (classic() || !_comp->hasFont(f))
		return false;
	_comp->addText(f, x, y, s, color, outline, boxW);
	return true;
}

// ---------------------------------------------------------------------------

void Layer::show(int scrollX256) {
	if (!_bb)
		return;
	const uint32 start = g_system->getMillis();
	const Graphics::Surface &out = _comp->compose(*_bb, scrollX256, _scrollY);
	debug(3, "Remaster: frame composed in %u ms", g_system->getMillis() - start);
	const Common::Pair<int, int> rows = _comp->changedRows();
	if (rows.first < rows.second)
		g_system->copyRectToScreen(out.getBasePtr(0, rows.first), out.pitch, 0, rows.first, out.w, rows.second - rows.first);
	g_system->updateScreen();
	_showMs = g_system->getMillis() - start;
	debug(4, "Remaster: shown at %u of the tick, %u ms", start - _tickStart, _showMs);
}

void Layer::present(const Graphics::Surface &bb8, int scrollX, int scrollY) {
	_bb = &bb8;
	_scrollFrom = _scrollTo;
	_scrollTo = scrollX;
	_scrollY = scrollY;
	_tickStart = g_system->getMillis();
	// cuts (location change, big jumps) are never interpolated
	if (!_smooth || !_paced || classic() || ABS(_scrollTo - _scrollFrom) > _desc.screenW / 4)
		_scrollFrom = _scrollTo;
	if (!classic()) {
		_comp->tickActors(_running, _cut || !_paced);
		_comp->tickFluid(_cut || !_paced);
	}
	_cut = false;
	show(_scrollFrom << 8);
}

void Layer::pace(uint32 tickMs) {
	_paced = true;
	const uint32 frameMs = 16;
	const bool scrolling = _scrollFrom != _scrollTo && _bb;
	const bool fluid = _bb && !classic() && _comp->fluidRunning();
	// pictures at even distances: what the one at the beginning of the tick cost does not move the next
	const uint32 pictures = MAX<uint32>(1, (tickMs + frameMs / 2) / frameMs);
	uint32 k = 1;
	while (true) {
		uint32 elapsed = g_system->getMillis() - _tickStart;
		if (elapsed + 2 >= tickMs)
			break;
		while (k < pictures && k * tickMs / pictures <= elapsed)
			k++;
		const bool last = k >= pictures;
		g_system->delayMillis(last ? tickMs - elapsed - 1 : k * tickMs / pictures - elapsed);
		const uint32 e = MIN<uint32>(g_system->getMillis() - _tickStart, tickMs);
		// a movement never slows the game down: no picture that would end after the tick
		if (!last && (scrolling || (fluid && e + _showMs <= tickMs))) {
			if (fluid)
				_comp->setFluidTime(e * 256 / tickMs);
			show((_scrollFrom << 8) + (int)(((int64)(_scrollTo - _scrollFrom) * 256 * e) / tickMs));
		}
	}
	if (scrolling) {
		_scrollFrom = _scrollTo;
		if (fluid)
			_comp->setFluidTime(256);
		show(_scrollTo << 8);
	}
}

// ---------------------------------------------------------------------------

bool Layer::handleEvent(Common::Event &ev) {
	switch (ev.type) {
	case Common::EVENT_KEYDOWN:
		if (ev.kbd.keycode == (Common::KeyCode)(Common::KEYCODE_F1 + _toggleKey - 1)) {
			if (!ev.kbdRepeat)
				toggle();
			return true;
		}
		return false;
	case Common::EVENT_KEYUP:
		return ev.kbd.keycode == (Common::KeyCode)(Common::KEYCODE_F1 + _toggleKey - 1);
	case Common::EVENT_MOUSEMOVE:
	case Common::EVENT_LBUTTONDOWN:
	case Common::EVENT_LBUTTONUP:
	case Common::EVENT_RBUTTONDOWN:
	case Common::EVENT_RBUTTONUP:
	case Common::EVENT_MBUTTONDOWN:
	case Common::EVENT_MBUTTONUP:
	case Common::EVENT_WHEELUP:
	case Common::EVENT_WHEELDOWN:
		ev.mouse = _comp->toGame(ev.mouse, _scrollTo);
		return false;
	default:
		return false;
	}
}

void Layer::warpMouse(int x, int y) {
	Common::Point p = _comp->toScreen(Common::Point(x, y));
	g_system->warpMouse(p.x, p.y);
}

void Layer::setCursor(const byte *pixels, int w, int h, int hotX, int hotY, byte keyColor) {
	const int S = scale(), ow = w * S;
	const int oh = MAX<int>(1, (h * _comp->outputHeight() + _desc.screenH / 2) / _desc.screenH);
	Common::Array<byte> big(ow * oh);
	for (int y = 0; y < oh; y++) {
		const byte *row = pixels + y * h / oh * w;
		for (int x = 0; x < ow; x++)
			big[y * ow + x] = row[x / S];
	}
	const Graphics::PixelFormat clut8 = Graphics::PixelFormat::createFormatCLUT8();
	CursorMan.replaceCursor(&big[0], ow, oh, hotX * S + S / 2, (hotY * 2 + 1) * oh / (h * 2), keyColor, &clut8);
}

// ---------------------------------------------------------------------------

Common::String Layer::text(const Common::String &original, const char *kind, const char *location, const char *speaker, int boxW) {
	if (!_dumpDir.empty())
		dumpText(original, kind, location, speaker, boxW);
	if (classic())
		return original;
	Common::String utf8;
	if (!_pack->text(textKey(original), utf8))
		return original;
	Common::U32String u(utf8.c_str(), Common::kUtf8);
	return u.encode(_desc.codePage);
}

bool Layer::playMusic(const Common::String &name) {
	stopMusic();
	uint32 from, to;
	Common::String base = _musicOn ? _pack->musicPath(name, from, to) : Common::String();
	if (base.empty())
		return false;
	Audio::SeekableAudioStream *stream = Audio::SeekableAudioStream::openStreamFile(Common::Path(base, '/'));
	if (!stream) {
		warning("Remaster: cannot decode %s", base.c_str());
		return false;
	}
	// the opening is heard once, then only from..to repeats
	const Audio::Timestamp start(from, stream->getRate()), end(to, stream->getRate());
	Audio::AudioStream *loop;
	if (start < end && end <= stream->getLength())
		loop = new Audio::SubLoopingAudioStream(stream, 0, start, end);
	else
		loop = Audio::makeLoopingAudioStream(stream, 0);
	g_system->getMixer()->playStream(Audio::Mixer::kMusicSoundType, &_music, loop);
	debug(1, "Remaster: music %s, repeats %u-%u ms", name.c_str(), from, to);
	updateMusic();
	return true;
}

void Layer::stopMusic() {
	g_system->getMixer()->stopHandle(_music);
}

void Layer::pauseMusic(bool pause) {
	_musicPaused = pause;
	updateMusic();
}

void Layer::updateMusic() {
	g_system->getMixer()->pauseHandle(_music, _musicPaused || classic());
}

bool Layer::musicReplaced() const {
	return !classic() && g_system->getMixer()->isSoundHandleActive(_music);
}

bool Layer::playVoice(const Common::String &original) {
	if (!_voices || classic() || _lang.empty() || original.empty())
		return false;
	Common::String base = _pack->voicePath(textKey(original), _lang);
	if (base.empty())
		return false;
	Audio::SeekableAudioStream *stream = Audio::SeekableAudioStream::openStreamFile(Common::Path(base, '/'));
	if (!stream)
		return false;
	g_system->getMixer()->stopHandle(_voice);
	g_system->getMixer()->playStream(Audio::Mixer::kSpeechSoundType, &_voice, stream);
	return true;
}

void Layer::stopVoice() {
	g_system->getMixer()->stopHandle(_voice);
}

bool Layer::isVoicePlaying() const {
	return g_system->getMixer()->isSoundHandleActive(_voice);
}

// ---------------------------------------------------------------------------

void Layer::dumpRaw(const Common::String &file, const byte *pixels, int w, int h, int pitch, byte transparent, const byte *pal) {
	Common::DumpFile out;
	Common::Path path(_dumpDir + "/" + file, '/');
	if (!out.open(path, true)) {
		warning("Remaster: can't write %s", file.c_str());
		return;
	}
	out.writeUint16LE(w);
	out.writeUint16LE(h);
	out.writeByte(transparent);
	out.write(pal, 768);
	for (int y = 0; y < h; y++)
		out.write(pixels + y * pitch, w);
	out.finalize();
}

void Layer::dumpText(const Common::String &original, const char *kind, const char *location, const char *speaker, int boxW) {
	uint32 key = textKey(original) ^ 0x5bd1e995;
	if (original.empty() || _dumped.contains(key))
		return;
	_dumped[key] = true;
	Common::String hex;
	for (uint i = 0; i < original.size(); i++)
		hex += Common::String::format("%02x", (byte)original[i]);
	if (!_textDump) {
		_textDump = new Common::DumpFile();
		if (!_textDump->open(Common::Path(_dumpDir + "/text.jsonl", '/'), true)) {
			delete _textDump;
			_textDump = nullptr;
			return;
		}
	}
	_textDump->writeString(Common::String::format("{\"hex\": \"%s\", \"kind\": \"%s\", \"location\": \"%s\", \"speaker\": \"%s\", \"box_w\": %d}\n",
		hex.c_str(), kind, location, speaker, boxW));
	_textDump->flush();
}

} // End of namespace Remaster
