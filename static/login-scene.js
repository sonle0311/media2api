/* Sign-in scene: drifting light that bends around the pointer, a glow that follows it, and feedback while the
   form is working. Decoration only; the form, i18n and authentication stay in login.html. */
(() => {
    'use strict';
    const canvas = document.getElementById('flowField');
    const root = document.documentElement;
    const ctx = canvas && canvas.getContext('2d');
    if (!ctx) return;

    const reduce = matchMedia('(prefers-reduced-motion: reduce)');
    const MINT = [52, 211, 153];
    const BLUE = [124, 179, 255];
    const pointer = {x: -9999, y: -9999, active: false};
    let width = 0;
    let height = 0;
    let particles = [];
    let frame = 0;
    let previous = 0;
    let clock = 0;
    let boost = 1;
    let glowQueued = false;

    const spawn = (anywhere) => ({
        x: anywhere ? Math.random() * width : -12,
        y: Math.random() * height,
        age: 0,
        life: 220 + Math.random() * 360,
        speed: 0.9 + Math.random() * 1.3,
        px: 0,
        py: 0,
    });

    function resize() {
        const ratio = Math.min(window.devicePixelRatio || 1, 2);
        width = innerWidth;
        height = innerHeight;
        canvas.width = Math.round(width * ratio);
        canvas.height = Math.round(height * ratio);
        ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
        const count = Math.round(Math.min(150, Math.max(40, (width * height) / 14000)));
        particles = Array.from({length: count}, () => spawn(true));
        if (reduce.matches) paintStill();
    }

    // The field: three slow waves, so neighbouring particles share a direction and read as streams.
    const angle = (x, y, time) => Math.sin(x * 0.0019 + time * 0.00021) * 1.25
        + Math.cos(y * 0.0026 - time * 0.00017) * 1.05
        + Math.sin((x + y) * 0.0011 + time * 0.0001) * 0.8;

    function step(particle, scale) {
        const a = angle(particle.x, particle.y, clock);
        let vx = (Math.cos(a) * particle.speed + 1.1) * boost;
        let vy = Math.sin(a) * particle.speed * boost;
        if (pointer.active) {
            const dx = particle.x - pointer.x;
            const dy = particle.y - pointer.y;
            const distance = Math.hypot(dx, dy);
            if (distance < 150 && distance > 0.5) {
                const pull = 1 - distance / 150;
                vx += (dx / distance) * pull * 2.4 - (dy / distance) * pull * 1.6;
                vy += (dy / distance) * pull * 2.4 + (dx / distance) * pull * 1.6;
            }
        }
        particle.px = particle.x;
        particle.py = particle.y;
        particle.x += vx * scale;
        particle.y += vy * scale;
        particle.age += scale;
        if (particle.age > particle.life || particle.x > width + 20 || particle.y < -20 || particle.y > height + 20) {
            Object.assign(particle, spawn(false), {px: -12});
            particle.py = particle.y;
        }
    }

    function draw(particle) {
        const ratio = Math.min(1, Math.max(0, particle.x / width));
        const red = Math.round(MINT[0] + (BLUE[0] - MINT[0]) * ratio);
        const green = Math.round(MINT[1] + (BLUE[1] - MINT[1]) * ratio);
        const blue = Math.round(MINT[2] + (BLUE[2] - MINT[2]) * ratio);
        const fade = Math.sin(Math.PI * Math.min(1, particle.age / particle.life));
        ctx.strokeStyle = `rgba(${red},${green},${blue},${(0.16 + fade * 0.55).toFixed(3)})`;
        ctx.beginPath();
        ctx.moveTo(particle.px, particle.py);
        ctx.lineTo(particle.x, particle.y);
        ctx.stroke();
    }

    function tick(now) {
        const scale = Math.min(2, (now - previous) / 16.67 || 1);
        previous = now;
        clock = now;
        ctx.globalCompositeOperation = 'destination-out';
        ctx.fillStyle = 'rgba(0,0,0,0.045)';
        ctx.fillRect(0, 0, width, height);
        ctx.globalCompositeOperation = 'lighter';
        ctx.lineWidth = 1.3;
        for (const particle of particles) {
            step(particle, scale);
            draw(particle);
        }
        frame = requestAnimationFrame(tick);
    }

    // With reduced motion the streams are drawn once and left alone.
    function paintStill() {
        ctx.clearRect(0, 0, width, height);
        ctx.globalCompositeOperation = 'lighter';
        ctx.lineWidth = 1.1;
        clock = 40000;
        for (let i = 0; i < 260; i += 1) {
            for (const particle of particles) {
                step(particle, 1.6);
                if (i % 3 === 0) draw(particle);
            }
        }
    }

    function start() {
        cancelAnimationFrame(frame);
        if (reduce.matches || document.hidden) return;
        previous = performance.now();
        frame = requestAnimationFrame(tick);
    }

    // The glow follows the pointer without touching layout: two custom properties, once per frame.
    function moveGlow() {
        glowQueued = false;
        root.style.setProperty('--mx', pointer.x + 'px');
        root.style.setProperty('--my', pointer.y + 'px');
    }

    addEventListener('pointermove', (event) => {
        pointer.x = event.clientX;
        pointer.y = event.clientY;
        pointer.active = true;
        if (!glowQueued && !reduce.matches) {
            glowQueued = true;
            requestAnimationFrame(moveGlow);
        }
    }, {passive: true});
    document.addEventListener('pointerleave', () => { pointer.active = false; });
    addEventListener('resize', resize);
    document.addEventListener('visibilitychange', start);
    reduce.addEventListener('change', () => { resize(); start(); });

    // Feedback while the form works: the streams speed up, and a refused sign-in shakes the card.
    const button = document.getElementById('loginButton');
    const card = document.querySelector('.login-card');
    if (button) {
        let working = false;
        new MutationObserver(() => {
            if (button.disabled) {
                working = true;
                boost = 2.8;
                document.body.classList.add('is-working');
            } else if (working) {
                working = false;
                boost = 1;
                document.body.classList.remove('is-working');
                if (card && !reduce.matches) {
                    card.classList.remove('is-denied');
                    void card.offsetWidth;
                    card.classList.add('is-denied');
                }
            }
        }).observe(button, {attributes: true, attributeFilter: ['disabled']});
    }
    if (card) card.addEventListener('animationend', (event) => {
        if (event.animationName === 'login-deny') card.classList.remove('is-denied');
    });

    resize();
    start();
})();
