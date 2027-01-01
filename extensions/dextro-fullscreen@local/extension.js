import GLib from 'gi://GLib';
import St from 'gi://St';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const HIT_WIDTH = 300;
const HIT_HEIGHT = 60;
const TOP_MARGIN = 12;
const POLL_MS = 100;
const WINDOWED_HIDE_MS = 3500;
const FULLSCREEN_HIDE_MS = 1500;

export default class DextroFullscreenExtension extends Extension {
    enable() {
        this._window = null;
        this._winSigs = [];
        this._pollId = 0;
        this._hideId = 0;

        this._pill = new St.Button({
            label: 'Fullscreen',
            style_class: 'dextro-fullscreen-pill',
            reactive: true,
            can_focus: false,
            track_hover: true,
            visible: false,
        });
        this._clickId = this._pill.connect('clicked', () => this._toggleFullscreen());
        Main.layoutManager.uiGroup.add_child(this._pill);

        this._focusId = global.display.connect('notify::focus-window', () => this._onFocus());
        this._overviewId = Main.overview.connect('showing', () => this._hidePill());
        this._onFocus();
    }

    disable() {
        this._detachWindow();
        if (this._focusId)
            global.display.disconnect(this._focusId);
        if (this._overviewId)
            Main.overview.disconnect(this._overviewId);
        this._focusId = 0;
        this._overviewId = 0;
        if (this._pill) {
            if (this._clickId)
                this._pill.disconnect(this._clickId);
            this._clickId = 0;
            if (this._pill.get_parent() === Main.layoutManager.uiGroup)
                Main.layoutManager.uiGroup.remove_child(this._pill);
            this._pill.destroy();
            this._pill = null;
        }
    }

    _isScrcpyWindow(win) {
        if (!win)
            return false;
        return [win.get_wm_class(), win.get_wm_class_instance(), win.get_title()]
            .some(s => (s ?? '').toLowerCase().includes('scrcpy'));
    }

    _onFocus() {
        const win = global.display.focus_window;
        if (!this._isScrcpyWindow(win))
            return this._detachWindow();
        if (win === this._window)
            return;

        this._detachWindow();
        this._window = win;
        this._winSigs = [
            win.connect('notify::fullscreen', () => this._syncMode()),
            win.connect('position-changed', () => this._pill?.visible && this._placePill()),
            win.connect('size-changed', () => this._pill?.visible && this._placePill()),
            win.connect('unmanaging', () => this._detachWindow()),
        ];
        this._pollId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, POLL_MS, () => this._poll());
        this._syncMode();
    }

    _detachWindow() {
        this._stopTimer('_pollId');
        this._stopTimer('_hideId');
        if (this._window) {
            this._winSigs.forEach(id => this._window.disconnect(id));
            this._window = null;
        }
        this._winSigs = [];
        this._hidePill();
    }

    _syncMode() {
        if (!this._window || !this._pill)
            return;
        this._stopTimer('_hideId');
        const full = this._window.is_fullscreen();
        this._pill.set_label(full ? 'Exit fullscreen' : 'Fullscreen');
        if (full) {
            this._hidePill();
        } else {
            this._showPill();
            this._scheduleHide(WINDOWED_HIDE_MS);
        }
    }

    _toggleFullscreen() {
        const win = this._window;
        if (!win)
            return;
        this._hidePill();
        win.is_fullscreen() ? win.unmake_fullscreen() : win.make_fullscreen();
    }

    _anchorRect() {
        if (!this._window)
            return null;
        const idx = this._window.get_monitor();
        const mon = (idx >= 0 && Main.layoutManager.monitors[idx]) ||
            Main.layoutManager.primaryMonitor || Main.layoutManager.monitors[0] || null;
        if (this._window.is_fullscreen())
            return mon;
        const rect = this._window.get_frame_rect();
        return rect?.width > 0 && rect?.height > 0 ? rect : mon;
    }

    _poll() {
        if (!this._window || !this._pill) {
            this._pollId = 0;
            return GLib.SOURCE_REMOVE;
        }
        if (Main.overview.visible) {
            this._hidePill();
            return GLib.SOURCE_CONTINUE;
        }
        const rect = this._anchorRect();
        if (!rect)
            return GLib.SOURCE_CONTINUE;

        const [px, py] = global.get_pointer();
        const cx = rect.x + rect.width / 2;
        const inZone = px >= cx - HIT_WIDTH / 2 && px <= cx + HIT_WIDTH / 2 &&
            py >= rect.y && py <= rect.y + HIT_HEIGHT;

        if (inZone || this._pill.hover) {
            this._stopTimer('_hideId');
            if (!this._pill.visible)
                this._showPill();
        } else if (this._pill.visible && !this._hideId) {
            this._scheduleHide(FULLSCREEN_HIDE_MS);
        }
        return GLib.SOURCE_CONTINUE;
    }

    _placePill() {
        const rect = this._anchorRect();
        if (!rect || !this._pill)
            return;
        const [, natW] = this._pill.get_preferred_width(-1);
        const w = natW > 0 ? natW : (this._pill.width || 120);
        this._pill.set_position(
            Math.round(rect.x + (rect.width - w) / 2),
            Math.round(rect.y + TOP_MARGIN));
    }

    _showPill() {
        if (!this._pill)
            return;
        this._pill.show();
        this._placePill();
        Main.layoutManager.uiGroup.set_child_above_sibling(this._pill, null);
    }

    _hidePill() {
        this._stopTimer('_hideId');
        this._pill?.hide();
    }

    _scheduleHide(delayMs) {
        this._stopTimer('_hideId');
        this._hideId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, delayMs, () => {
            this._hideId = 0;
            if (this._pill && !this._pill.hover)
                this._pill.hide();
            return GLib.SOURCE_REMOVE;
        });
    }

    _stopTimer(prop) {
        if (this[prop]) {
            GLib.source_remove(this[prop]);
            this[prop] = 0;
        }
    }
}
