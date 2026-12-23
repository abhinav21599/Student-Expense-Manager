// Original articulated student avatar. Keep the illustration if WebGL is unavailable.
import * as T from "./vendor/three.module.min.js";

const portrait = document.querySelector("#portrait");
const canvas = document.createElement("canvas");
const context = canvas.getContext("webgl2", {alpha:true, antialias:true});
if (context) mount();

function mount() {
  const renderer = new T.WebGLRenderer({canvas, context, alpha:true, antialias:true});
  renderer.setSize(360, 248, false);
  const scene = new T.Scene();
  const camera = new T.OrthographicCamera(-2,2,1.55,-1.2,.1,20);
  camera.position.z = 6;
  scene.add(new T.HemisphereLight(0xfff6ff,0xffdbbb,1.7));
  for (const [x,y,z,power] of [[-3,5,4,2.2],[3,3,-2,3],[2,0,4,.6]]) {
    const light = new T.DirectionalLight(0xffffff,power);
    light.position.set(x,y,z);
    scene.add(light);
  }
  const head = new T.Group();
  scene.add(head);
  const orb = new T.SphereGeometry(1,24,16);
  function mesh(parent, geometry, color, x,y,z) {
    const obj = new T.Mesh(geometry,new T.MeshStandardMaterial({color,roughness:.57}));
    obj.position.set(x,y,z);
    parent.add(obj);
    return obj;
  }
  function oval(parent,color,x,y,z,w,h,d) {
    const obj = mesh(parent,orb,color,x,y,z);
    obj.scale.set(w,h,d);
    return obj;
  }
  function curve(parent,color,size,...coords) {
    const path = new T.CatmullRomCurve3(coords.map(v => new T.Vector3(...v)));
    return mesh(parent,new T.TubeGeometry(path,22,size,8),color,0,0,0);
  }
  const skin=0xc47a52, hair=0x23172b, frame=0x443049;
  oval(scene,0x6952cc,0,-1.38,0,.96,.59,.56);
  oval(scene,skin,0,-.76,0,.24,.38,.25);
  oval(head,hair,0,.12,-.25,.94,1.1,.79);
  oval(head,hair,0,1,-.4,.54,.46,.5);
  oval(head,skin,0,.09,0,.8,.94,.76);
  const eyes=[];
  for (const s of [-1,1]) {
    oval(scene,0x9974ff,s*.32,-.99,.24,.5,.2,.42).rotation.z=s*.36;
    curve(scene,0xfff8ee,.02,[s*.24,-.96,.62],[s*.22,-1.1,.65],[s*.26,-1.3,.63]);
    oval(head,skin,s*.78,-.13,0,.15,.22,.16);
    oval(head,0xffca45,s*.82,-.33,.11,.063,.08,.06);
    const eye = new T.Group();
    head.add(eye);
    eye.position.set(s*.307,.04,.687);
    eyes.push(eye);
    oval(eye,0xfff9ed,0,0,0,.154,.171,.064);
    oval(eye,0x39212b,-s*.016,0,.048,.107,.142,.045);
    oval(eye,0x100d1b,-s*.016,0,.073,.073,.099,.031);
    oval(eye,0xffffff,-.042,.055,.105,.025,.03,.012);
    mesh(head,new T.TorusGeometry(.268,.021,10,48),frame,s*.307,.04,.81);
    curve(head,frame,.019,[s*.57,.06,.81],[s*.76,.05,.49],[s*.81,0,.04]);
    curve(head,hair,.036,[s*.16,.335,.692],[s*.325,.39,.608],[s*.47,.347,.55]);
    oval(head,hair,s*.73,.51,.28,.15,.46,.22).rotation.z=s*.25;
  }
  oval(head,hair,-.22,.765,.42,.62,.265,.276).rotation.z=.43;
  oval(head,hair,.49,.735,.412,.4,.243,.23).rotation.z=-.7;
  curve(head,frame,.02,[-.05,.07,.81],[0,.09,.82],[.05,.07,.81]);
  oval(head,skin,0,-.14,.752,.088,.081,.072);
  const mouth=oval(head,0x662039,0,-.37,.67,.133,.04,.031);
  curve(head,0x692437,.018,[-.17,-.334,.667],[0,-.397,.675],[.17,-.334,.667]);
  portrait.replaceChildren(canvas);
  const reduce=matchMedia("(prefers-reduced-motion: reduce)");
  let yaw=0, pitch=0, visible=false, frameId, timer;
  document.addEventListener("pointermove", e => {
    if (!visible || reduce.matches) return;
    const box=portrait.getBoundingClientRect();
    yaw=T.MathUtils.clamp((e.clientX-box.left-box.width/2)/850,-.55,.55);
    pitch=T.MathUtils.clamp((e.clientY-box.top-box.height/2)/860,-.28,.28);
  });
  document.documentElement.addEventListener("pointerleave",()=>{yaw=0; pitch=0;});
  let lastFrame = -Infinity;
  function draw(time=0) {
    if (time && time - lastFrame < 40) {
      frameId = requestAnimationFrame(draw);
      return;
    }
    lastFrame = time;
    const still=reduce.matches;
    head.rotation.y=still ? 0 : T.MathUtils.lerp(head.rotation.y,yaw,.1);
    head.rotation.x=still ? 0 : T.MathUtils.lerp(head.rotation.x,pitch,.1);
    head.position.y=still ? 0 : .019*Math.sin(time*.002);
    const blink=still ? 1 : Math.min(1,Math.abs(time%4100-2050)/110+.05);
    eyes.forEach(eye=>eye.scale.y=blink);
    mouth.scale.y=!still && window.speechSynthesis?.speaking ? .075+.035*Math.sin(time*.023) : .04;
    renderer.render(scene,camera);
    if (visible && !still) {
      // Rest between blinks when the head is still, especially on software WebGL.
      const moving = Math.abs(head.rotation.y-yaw)+Math.abs(head.rotation.x-pitch) > .005;
      const idle = !moving && blink === 1 && !window.speechSynthesis?.speaking;
      timer = setTimeout(() => { frameId=requestAnimationFrame(draw); }, idle ? 110 : 32);
    }
  }
  function refresh() {
    clearTimeout(timer);
    cancelAnimationFrame(frameId);
    if (visible) draw();
  }
  reduce.addEventListener("change",refresh);
  new IntersectionObserver(([entry])=>{visible=entry.isIntersecting; refresh();}).observe(portrait);
}
