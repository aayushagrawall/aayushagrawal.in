import * as THREE from 'three';
import Application from '../Application';
import BakedRoom from './BakedRoom';
import UIEventBus from '../UI/EventBus';
import { LIVE_ROOM, REDUCED_MOTION, TOUCH } from '../config';

/**
 * Live visitors: everyone in the room at the same time sees where the others are pointing, as a
 * small glowing light in that person's colour, plus a "2 people here" note in the corner.
 * Each room connects to a Durable Object on files.aayushagrawal.in (the files repo, src/room.js)
 * once the room has opened, and sends where its pointer meets the room (a few times a second,
 * only while it moves). Nothing else is sent; visitors see each other only as colours.
 * Off for automated browsers (PageSpeed and the like) and with ?live=0.
 */

type Ghost = { sprite: THREE.Sprite; target: THREE.Vector3; seen: number; shown: boolean };

const URL_LIVE = 'wss://files.aayushagrawal.in/live';
const SEND_EVERY = 120; // ms between position updates at most
const STALE = 20000; // a light dims when its visitor hasn't moved for this long

export default class Presence {
    application: Application;
    scene: THREE.Scene;
    room: BakedRoom;
    ws: WebSocket | null = null;
    ghosts: { [id: string]: Ghost } = {};
    raycaster = new THREE.Raycaster();
    pointer = new THREE.Vector2(-9, -9);
    lastSent = 0;
    lastPoint = new THREE.Vector3(1e9, 0, 0);
    pending = false;
    tries = 0;
    badge: HTMLDivElement;
    texture: THREE.Texture;
    closedByUs = false;
    pingTimer = 0;

    constructor(room: BakedRoom) {
        this.application = new Application();
        this.scene = this.application.scene;
        this.room = room;
        if (!Presence.wanted()) return;
        this.texture = this.glowTexture();
        this.badge = this.makeBadge();
        UIEventBus.on('loadingScreenDone', () => this.connect());
        this.wirePointer();
        document.addEventListener('visibilitychange', () => {
            if (document.hidden) this.disconnect();
            else this.connect();
        });
        window.addEventListener('pagehide', () => this.disconnect());
    }

    static wanted() {
        if (!LIVE_ROOM || typeof WebSocket === 'undefined') return false;
        try {
            if ((navigator as any).webdriver) return false; // PageSpeed, tests, crawlers
            const q = new URLSearchParams(window.location.search).get('live');
            if (q === '0') return false;
            // only the real site joins the real room (and a local copy with ?live=1)
            return /(^|\.)aayushagrawal\.in$/.test(location.hostname) || q === '1';
        } catch (e) {
            return false;
        }
    }

    // a local copy can be pointed at a local Worker: ?live=1&liveurl=ws://127.0.0.1:8787/live
    static url() {
        try {
            const u = new URLSearchParams(window.location.search).get('liveurl');
            if (u && /^(localhost|127\.0\.0\.1)$/.test(location.hostname) && /^wss?:\/\//.test(u)) return u;
        } catch (e) {}
        return URL_LIVE;
    }

    // ------------------------------------------------------------ connection
    connect() {
        if (this.ws || document.hidden) return;
        this.closedByUs = false;
        let ws: WebSocket;
        try {
            ws = new WebSocket(Presence.url());
        } catch (e) {
            return;
        }
        this.ws = ws;
        ws.onopen = () => {
            this.tries = 0;
            window.clearInterval(this.pingTimer);
            this.pingTimer = window.setInterval(() => ws.readyState === 1 && ws.send('ping'), 45000);
            if (this.lastPoint.x < 1e8) this.send(this.lastPoint, true);
        };
        ws.onmessage = (e) => this.onMessage(e.data);
        ws.onclose = () => {
            window.clearInterval(this.pingTimer);
            this.ws = null;
            this.clear();
            if (this.closedByUs || document.hidden || this.tries >= 6) return;
            const wait = Math.min(30000, 1500 * 2 ** this.tries++);
            window.setTimeout(() => this.connect(), wait);
        };
    }

    disconnect() {
        this.closedByUs = true;
        if (this.ws) this.ws.close(1000);
        this.ws = null;
        this.clear();
    }

    onMessage(data: any) {
        if (data === 'pong') return;
        let m: any;
        try {
            m = JSON.parse(data);
        } catch (e) {
            return;
        }
        if (m.t === 'hello') {
            this.clear();
            for (const o of m.others || []) this.add(o.id, o.c, o.p);
        } else if (m.t === 'join') this.add(m.id, m.c, null);
        else if (m.t === 'p') this.move(m.id, m.p);
        else if (m.t === 'leave') this.remove(m.id);
        this.updateBadge();
    }

    // ------------------------------------------------------------ other visitors
    add(id: string, colour: string, p: number[] | null) {
        if (this.ghosts[id]) return;
        // drawn over the furniture, so a visitor pointing under the desk still shows
        // and the same size on screen however far away it is
        const mat = new THREE.SpriteMaterial({
            map: this.texture,
            color: new THREE.Color(colour),
            transparent: true,
            depthWrite: false,
            depthTest: false,
            sizeAttenuation: false,
            opacity: 0,
        });
        const sprite = new THREE.Sprite(mat);
        sprite.scale.setScalar(0.09);
        sprite.renderOrder = 10;
        sprite.visible = false;
        this.scene.add(sprite);
        this.ghosts[id] = { sprite, target: new THREE.Vector3(), seen: performance.now(), shown: false };
        if (p) this.move(id, p);
    }

    move(id: string, p: number[]) {
        const g = this.ghosts[id];
        if (!g || !Array.isArray(p)) return;
        g.target.set(p[0], p[1], p[2]);
        g.seen = performance.now();
        if (!g.shown) {
            g.sprite.position.copy(g.target);
            g.sprite.visible = true;
            g.shown = true;
        }
    }

    remove(id: string) {
        const g = this.ghosts[id];
        if (!g) return;
        this.scene.remove(g.sprite);
        g.sprite.material.dispose();
        delete this.ghosts[id];
    }

    clear() {
        Object.keys(this.ghosts).forEach((id) => this.remove(id));
        this.updateBadge();
    }

    update() {
        if (!this.ws && !Object.keys(this.ghosts).length) return;
        if (this.pending) this.flush();
        const now = performance.now();
        for (const id in this.ghosts) {
            const g = this.ghosts[id];
            if (!g.shown) continue;
            g.sprite.position.lerp(g.target, REDUCED_MOTION ? 1 : 0.18);
            const fresh = now - g.seen < STALE;
            const pulse = REDUCED_MOTION ? 1 : 0.85 + 0.15 * Math.sin(now / 380 + id.charCodeAt(0));
            const want = (fresh ? 0.95 : 0.35) * pulse;
            const m = g.sprite.material as THREE.SpriteMaterial;
            m.opacity += (want - m.opacity) * 0.25;
        }
    }

    // ------------------------------------------------------------ my pointer
    wirePointer() {
        const set = (x: number, y: number) => {
            this.pointer.set((x / window.innerWidth) * 2 - 1, -(y / window.innerHeight) * 2 + 1);
            this.pending = true;
        };
        window.addEventListener('mousemove', (e: any) => {
            if (e.inComputer) return;
            set(e.clientX, e.clientY);
        });
        if (TOUCH) {
            const t = (e: TouchEvent) => e.touches[0] && set(e.touches[0].clientX, e.touches[0].clientY);
            window.addEventListener('touchstart', t, { passive: true });
            window.addEventListener('touchmove', t, { passive: true });
        }
    }

    // where the pointer meets the room, sent at most every SEND_EVERY ms and only if it moved
    flush() {
        const now = performance.now();
        if (now - this.lastSent < SEND_EVERY || !this.ws || this.ws.readyState !== 1) return;
        this.pending = false;
        const cam = (this.application as any).camera && (this.application as any).camera.instance;
        const target = this.room.raycastTarget;
        if (!cam || !target) return;
        this.raycaster.setFromCamera(this.pointer, cam);
        const hit = this.raycaster.intersectObject(target, true)[0];
        if (!hit) return;
        // just in front of the surface, so the light isn't half inside the wall
        const p = hit.point.clone().addScaledVector(this.raycaster.ray.direction, -60);
        if (p.distanceTo(this.lastPoint) < 40) return;
        this.send(p);
    }

    send(p: THREE.Vector3, force = false) {
        if (!this.ws || this.ws.readyState !== 1) return;
        this.lastSent = performance.now();
        this.lastPoint.copy(p);
        this.ws.send(JSON.stringify({ p: [Math.round(p.x), Math.round(p.y), Math.round(p.z)] }));
        if (force) this.pending = false;
    }

    // ------------------------------------------------------------ looks
    glowTexture() {
        const c = document.createElement('canvas');
        c.width = c.height = 128;
        const g = c.getContext('2d')!;
        const grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
        // a solid dot in the visitor's colour, a thin dark ring so it shows on any surface,
        // and a soft halo (the sprite's colour tints the white parts)
        grd.addColorStop(0, 'rgba(255,255,255,1)');
        grd.addColorStop(0.2, 'rgba(255,255,255,1)');
        grd.addColorStop(0.23, 'rgba(0,0,0,0.75)');
        grd.addColorStop(0.28, 'rgba(0,0,0,0.35)');
        grd.addColorStop(0.31, 'rgba(255,255,255,0.5)');
        grd.addColorStop(0.6, 'rgba(255,255,255,0.15)');
        grd.addColorStop(1, 'rgba(255,255,255,0)');
        g.fillStyle = grd;
        g.fillRect(0, 0, 128, 128);
        return new THREE.CanvasTexture(c);
    }

    makeBadge() {
        const b = document.createElement('div');
        b.id = 'live-visitors';
        b.setAttribute('role', 'status');
        b.style.cssText =
            'position:fixed;left:12px;bottom:12px;z-index:1000;padding:6px 10px;background:rgba(0,0,0,.55);color:#fff;font:12px/1.2 monospace;border:1px solid rgba(255,255,255,.35);pointer-events:none;display:none;letter-spacing:.02em';
        document.body.appendChild(b);
        return b;
    }

    updateBadge() {
        if (!this.badge) return;
        const n = Object.keys(this.ghosts).length;
        this.badge.style.display = n ? 'block' : 'none';
        this.badge.textContent = n === 1 ? '● 1 other person is here' : `● ${n} other people are here`;
    }
}
