// Sound, placed around the listener. Browsers only allow it after a first tap or key.
export class Sound {
  constructor(volume = 0.8) {
    this.buffers = new Map();
    this.volume = volume;
  }

  wake() {
    if (!this.context) {
      const Context = window.AudioContext ?? window.webkitAudioContext;
      if (!Context) return;
      this.context = new Context();
      this.master = this.context.createGain();
      const soft = this.context.createDynamicsCompressor();
      this.master.connect(soft).connect(this.context.destination);
      this.setVolume(this.volume);
    }
    if (this.context.state !== 'running') this.context.resume().catch(() => {});
  }

  setVolume(volume) {
    this.volume = volume;
    if (this.master) this.master.gain.value = volume;
  }

  load(names) {
    if (!this.context) return Promise.resolve();
    return Promise.all(names.filter(n => !this.buffers.has(n)).map(async name => {
      this.buffers.set(name, null);
      try {
        const data = await (await fetch(`assets/sounds/${name}.mp3`)).arrayBuffer();
        this.buffers.set(name, await new Promise((done, fail) => this.context.decodeAudioData(data, done, fail)));
      } catch { this.buffers.delete(name); }        // the game plays on without it
    }));
  }

  /** at: a place in the world, or null for a sound of your own. */
  play(name, at = null, volume = 1, rate = 1, reach = 6) {
    const buffer = this.buffers.get(name);
    if (!buffer || this.context.state !== 'running') return;
    const source = this.context.createBufferSource(), gain = this.context.createGain();
    source.buffer = buffer;
    source.playbackRate.value = rate;
    gain.gain.value = volume;
    source.connect(gain);
    if (at) {
      const far = this.ear ? Math.hypot(at.x - this.ear.x, at.y - this.ear.y, at.z - this.ear.z) : 0;
      if (far > reach * 25) return;
      const place = this.context.createPanner();
      Object.assign(place, { panningModel: 'equalpower', distanceModel: 'inverse', refDistance: reach, rolloffFactor: 1.2 });
      if (place.positionX) { place.positionX.value = at.x; place.positionY.value = at.y; place.positionZ.value = at.z; } else place.setPosition(at.x, at.y, at.z);
      const dull = this.context.createBiquadFilter();                                         // far shots lose their crack
      dull.type = 'lowpass';
      dull.frequency.value = Math.max(700, 18000 * Math.exp(-far / 28));
      gain.connect(dull).connect(place).connect(this.master);
    } else gain.connect(this.master);
    source.start();
  }

  loop(name, volume) {
    this.stopLoop();
    const buffer = this.buffers.get(name);
    if (!buffer) return;
    const source = this.context.createBufferSource(), gain = this.context.createGain();
    source.buffer = buffer;
    source.loop = true;
    source.loopStart = 0.05;                        // mp3 adds a little silence at both ends
    source.loopEnd = buffer.duration - 0.05;
    gain.gain.value = volume;
    source.connect(gain).connect(this.master);
    source.start();
    this.looping = source;
  }

  stopLoop() {
    this.looping?.stop();
    this.looping = null;
  }

  hearFrom(p, yaw) {
    this.ear = p;
    if (!this.context) return;
    const ear = this.context.listener, x = Math.sin(yaw), z = Math.cos(yaw);
    if (ear.positionX) {
      ear.positionX.value = p.x; ear.positionY.value = p.y; ear.positionZ.value = p.z;
      ear.forwardX.value = x; ear.forwardY.value = 0; ear.forwardZ.value = z;
      ear.upX.value = 0; ear.upY.value = 1; ear.upZ.value = 0;
    } else {
      ear.setPosition(p.x, p.y, p.z);
      ear.setOrientation(x, 0, z, 0, 1, 0);
    }
  }
}
