/* Sutradhar scene — original WebGL1 code, no libraries.
 *   1. fullscreen fragment shader: domain-warped aurora + a ray-marched LIQUID 3D CORE (metaball SDF) + liquid page wipe
 *   2. point sprites: parallax particle field
 * The core reacts to the microphone level (uLevel), the assistant state (uTint) and scroll (uCoreScale / uScroll). */
(function () {
  const VERT = `
    attribute vec2 aPos; varying vec2 vUv;
    void main(){ vUv = aPos*.5+.5; gl_Position = vec4(aPos,0.,1.); }`;

  const FRAG = `
    precision highp float;
    varying vec2 vUv;
    uniform vec2 uRes, uMouse, uCore, uWipeC;
    uniform float uTime, uLevel, uScroll, uWipe, uCoreScale, uHue, uQuality;
    uniform vec3 uTint;

    float hash(vec2 p){ p = fract(p*vec2(123.34,456.21)); p += dot(p,p+45.32); return fract(p.x*p.y); }
    float noise(vec2 p){
      vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
      return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x), mix(hash(i+vec2(0.,1.)),hash(i+vec2(1.,1.)),f.x), f.y);
    }
    float fbm(vec2 p){ float v=0., a=.5; for(int i=0;i<5;i++){ v += a*noise(p); p = p*2.02+vec2(1.7,9.2); a *= .5; } return v; }

    vec3 aurora(vec2 uv, float t){
      vec2 p = uv*vec2(uRes.x/uRes.y,1.)*1.35;
      vec2 q = vec2(fbm(p+vec2(0.,t*.05)), fbm(p+vec2(5.2,1.3)-t*.04));
      vec2 r = vec2(fbm(p+3.*q+vec2(1.7,9.2)+t*.08), fbm(p+3.*q+vec2(8.3,2.8)-t*.06));
      float f = fbm(p+3.*r+uScroll*.8);
      vec3 col = mix(vec3(.015,.03,.10), vec3(.04,.18,.40), clamp(f*f*2.2,0.,1.));
      col = mix(col, vec3(.33,.11,.62), clamp(length(q)*.7,0.,1.)*.5);
      col = mix(col, uTint*.6, clamp(r.x*.9,0.,1.)*.32);
      return col;
    }

    // ---- liquid core: one sphere + three orbiting nodes (the three languages) fused with a smooth minimum
    float smin(float a,float b,float k){ float h = clamp(.5+.5*(b-a)/k,0.,1.); return mix(b,a,h)-k*h*(1.-h); }
    float map(vec3 p){
      float t = uTime;
      float d = length(p) - (.50 + .05*sin(t*1.3) + .10*uLevel);
      d += .03*sin(p.x*7.+t*1.4)*sin(p.y*6.-t*1.1)*sin(p.z*8.+t*.9)*(1.+3.*uLevel);
      for(int i=0;i<3;i++){
        float a = t*.55 + float(i)*2.0944;
        vec3 c = vec3(cos(a)*.98, sin(a*1.3+float(i))*.38, sin(a)*.98);
        d = smin(d, length(p-c)-(.15+.03*uLevel), .34);
      }
      return d;
    }
    vec3 normalAt(vec3 p){
      vec2 e = vec2(.004,-.004);
      return normalize(e.xyy*map(p+e.xyy)+e.yyx*map(p+e.yyx)+e.yxy*map(p+e.yxy)+e.xxx*map(p+e.xxx));
    }
    mat2 rot(float a){ float c=cos(a), s=sin(a); return mat2(c,-s,s,c); }

    void main(){
      vec2 uv = vUv;
      float asp = uRes.x/uRes.y;
      vec3 col = aurora(uv, uTime);

      vec2 p = (uv-uCore)*vec2(asp,1.)/max(uCoreScale,.05);
      float R = length(p);
      if(R < 1.45){
        vec3 ro = vec3(0.,0.,3.3), rd = normalize(vec3(p*.85,-2.0));
        float ay = (uMouse.x-.5)*.9 + uTime*.12, ax = (uMouse.y-.5)*.6;
        ro.xz *= rot(ay); rd.xz *= rot(ay); ro.yz *= rot(ax); rd.yz *= rot(ax);
        float t = 1.2, glow = 0., hit = 0.; vec3 pos = ro;
        for(int i=0;i<64;i++){
          if(float(i) > uQuality) break;
          pos = ro + rd*t;
          float d = map(pos);
          glow += .012/(.03+d*d*6.);
          if(d < .002){ hit = 1.; break; }
          t += d*.85;
          if(t > 6.) break;
        }
        vec3 core = vec3(0.);
        if(hit > .5){
          vec3 n = normalAt(pos), v = -rd, L = normalize(vec3(.5,.8,.6));
          float fres = pow(1.-max(dot(n,v),0.),3.);
          vec3 refl = reflect(rd,n);
          vec3 bg = aurora(uv + n.xy*.07, uTime)*1.5 + aurora(uv - n.xy*.05 + .1, uTime)*.3*vec3(1.,.5,1.);
          vec3 irid = .5+.5*cos(6.2831*(vec3(0.,.33,.67)+dot(n,vec3(.3,.5,.7))*.8+uTime*.05+uHue));
          vec3 base = mix(bg, irid*.55+uTint*.45, .5);
          core = base*(.35+.65*max(dot(n,L),0.)) + fres*(uTint*1.3+.25)
               + pow(max(dot(refl,L),0.),48.)*1.3 + uTint*exp(-length(pos)*2.0)*(.55+uLevel*1.8);
        }
        float edge = smoothstep(1.45,.9,R);
        col += uTint*glow*.28*edge;
        col = mix(col, core, hit*edge);
      }

      // liquid page wipe: a blob grows from the clicked control, its rim refracts the aurora
      if(uWipe > .001){
        vec2 d2 = (uv-uWipeC)*vec2(asp,1.);
        float ang = atan(d2.y,d2.x);
        float rad = uWipe*2.1 + (.07*sin(ang*5.+uTime*3.)+.05*noise(d2*5.+uTime))*sin(uWipe*3.1416);
        float L2 = length(d2);
        float inside = smoothstep(rad, rad-.02, L2);
        float ring = smoothstep(.06,0.,abs(L2-rad));
        vec3 liquid = aurora(uv*1.2+vec2(.3,.1), uTime*1.7)*1.9 + uTint*.18;
        col = mix(col, liquid, inside*.82) + ring*vec3(.45,.85,1.)*.7;
      }

      col += (hash(uv*uRes+uTime)-.5)*.018;                         // film grain hides banding
      col *= smoothstep(1.35,.35,length((uv-.5)*vec2(asp,1.)));     // vignette
      gl_FragColor = vec4(col,1.);
    }`;

  const PVERT = `
    attribute float aId; uniform float uTime,uScroll,uDpr; uniform vec2 uMouse;
    varying float vA;
    float h(vec2 p){ p = fract(p*vec2(123.34,456.21)); p += dot(p,p+45.32); return fract(p.x*p.y); }
    void main(){
      vec2 p = vec2(h(vec2(aId,1.)), h(vec2(aId,2.))); float z = h(vec2(aId,3.));
      p.y = fract(p.y + uTime*(.008+z*.02) + uScroll*z*.25); p.x += .03*sin(uTime*.4+aId);
      p += (uMouse-.5)*z*.07;
      gl_Position = vec4(p*2.-1.,0.,1.); gl_PointSize = (1.2+z*3.2)*uDpr; vA = .2+.55*z;
    }`;
  const PFRAG = `
    precision mediump float; varying float vA; uniform vec3 uTint;
    void main(){ float d = length(gl_PointCoord-.5)*2.; float a = smoothstep(1.,0.,d)*vA; gl_FragColor = vec4(mix(vec3(.7,.9,1.),uTint,.5),a); }`;

  function compile(gl, type, src) {
    const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  }
  function program(gl, v, f) {
    const p = gl.createProgram(); gl.attachShader(p, compile(gl, gl.VERTEX_SHADER, v)); gl.attachShader(p, compile(gl, gl.FRAGMENT_SHADER, f));
    gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p)); return p;
  }

  class Scene {
    constructor(canvas) {
      this.canvas = canvas;
      const gl = this.gl = canvas.getContext('webgl', { antialias: false, alpha: false, powerPreference: 'high-performance', preserveDrawingBuffer: true });
      if (!gl) throw new Error('WebGL unavailable');
      this.main = program(gl, VERT, FRAG);
      this.parts = program(gl, PVERT, PFRAG);
      const quad = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, quad);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); this.quad = quad;
      const N = 150, ids = new Float32Array(N); for (let i = 0; i < N; i++) ids[i] = i + 1;
      const pb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, pb); gl.bufferData(gl.ARRAY_BUFFER, ids, gl.STATIC_DRAW); this.pbuf = pb; this.N = N;
      this.u = {}; this.pu = {};
      ['uRes', 'uMouse', 'uCore', 'uWipeC', 'uTime', 'uLevel', 'uScroll', 'uWipe', 'uCoreScale', 'uHue', 'uQuality', 'uTint'].forEach(n => this.u[n] = gl.getUniformLocation(this.main, n));
      ['uTime', 'uScroll', 'uDpr', 'uMouse', 'uTint'].forEach(n => this.pu[n] = gl.getUniformLocation(this.parts, n));
      // state the page animates
      this.s = { time: 0, level: 0, scroll: 0, wipe: 0, wipeC: [.5, .5], coreScale: 1, core: [.5, .5], mouse: [.5, .5], hue: 0, tint: [0, .9, 1], quality: 56 };
      this.scale = 0.7; this.frameMs = 16; this.slow = 0; this.last = performance.now(); this.running = true; this.static = false;
      this.resize();
    }
    resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2), w = Math.max(2, Math.floor(innerWidth * dpr * this.scale)), h = Math.max(2, Math.floor(innerHeight * dpr * this.scale));
      if (this.canvas.width !== w || this.canvas.height !== h) { this.canvas.width = w; this.canvas.height = h; }
      this.dpr = dpr;
    }
    adapt(dt) {                                   // keep it smooth on weak GPUs: trade resolution + march steps for frame time
      this.frameMs += (dt - this.frameMs) * 0.08;
      if (this.frameMs > 26) { this.slow++; } else { this.slow = Math.max(0, this.slow - 1); }
      if (this.slow > 40 && this.scale > 0.4) { this.scale -= 0.1; this.s.quality = Math.max(28, this.s.quality - 8); this.slow = 0; this.resize(); }
      else if (this.frameMs < 12 && this.scale < 0.95 && this.slow === 0 && Math.random() < 0.01) { this.scale += 0.05; this.s.quality = Math.min(64, this.s.quality + 4); this.resize(); }
    }
    draw(now) {
      const gl = this.gl, s = this.s, dt = now - this.last; this.last = now; if (!this.static) this.adapt(dt);
      gl.viewport(0, 0, this.canvas.width, this.canvas.height);
      gl.useProgram(this.main); gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
      const loc = gl.getAttribLocation(this.main, 'aPos'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
      const u = this.u;
      gl.uniform2f(u.uRes, this.canvas.width, this.canvas.height); gl.uniform2f(u.uMouse, s.mouse[0], s.mouse[1]);
      gl.uniform2f(u.uCore, s.core[0], s.core[1]); gl.uniform2f(u.uWipeC, s.wipeC[0], s.wipeC[1]);
      gl.uniform1f(u.uTime, s.time); gl.uniform1f(u.uLevel, s.level); gl.uniform1f(u.uScroll, s.scroll); gl.uniform1f(u.uWipe, s.wipe);
      gl.uniform1f(u.uCoreScale, s.coreScale); gl.uniform1f(u.uHue, s.hue); gl.uniform1f(u.uQuality, s.quality); gl.uniform3f(u.uTint, s.tint[0], s.tint[1], s.tint[2]);
      gl.disable(gl.BLEND); gl.drawArrays(gl.TRIANGLES, 0, 3);
      // particles on top, additive
      gl.useProgram(this.parts); gl.bindBuffer(gl.ARRAY_BUFFER, this.pbuf);
      const pl = gl.getAttribLocation(this.parts, 'aId'); gl.enableVertexAttribArray(pl); gl.vertexAttribPointer(pl, 1, gl.FLOAT, false, 0, 0);
      const p = this.pu; gl.uniform1f(p.uTime, s.time); gl.uniform1f(p.uScroll, s.scroll); gl.uniform1f(p.uDpr, this.dpr * this.scale);
      gl.uniform2f(p.uMouse, s.mouse[0], s.mouse[1]); gl.uniform3f(p.uTint, s.tint[0], s.tint[1], s.tint[2]);
      gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE); gl.drawArrays(gl.POINTS, 0, this.N);
      const err = gl.getError(); return err;
    }
  }
  window.SutraScene = Scene;
})();
