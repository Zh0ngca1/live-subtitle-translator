class Frames extends AudioWorkletProcessor {
  constructor() {
    super();
    this.samples = new Int16Array(1024);
    this.offset = 0;
    this.peak = 0;
    this.port.onmessage = () => { this.peak = this.offset = 0; };
  }
  process(inputs) {
    const a = inputs[0]?.[0];
    if (!a) return true;
    for (const x of a) {
      const y = Math.max(-1, Math.min(1, x));
      this.peak = Math.max(this.peak, Math.abs(y));
      this.samples[this.offset++] = Math.round(y * 32767);
      if (this.offset === this.samples.length) {
        this.port.postMessage({buf:this.samples.buffer, audible:this.peak > 0.002}, [this.samples.buffer]);
        this.samples = new Int16Array(1024);
        this.peak = this.offset = 0;
      }
    }
    return true;
  }
}
registerProcessor('caption-frames', Frames);
