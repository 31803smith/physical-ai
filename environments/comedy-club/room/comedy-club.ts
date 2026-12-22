import { makeCrowd } from './comedy-club-crowd'

// THE LOW CEILING. Metres, +Y up. The open side of the stage is +X.
// Textures, lettering, fixtures and furniture are built here, without art downloads.
export async function build(ctx) {
  const T = ctx.THREE
  const { world, common } = ctx.kit
  const { box, part, surface, merge, release } = common
  const { sin, cos, PI, atan2 } = Math
  const root = new T.Group()
  root.name = 'comedy-club'
  const hall = new T.Group()
  root.add(hall)
  const floor = -1.15
  const ink = surface('#17131c', .54)
  const brass = surface('#d89b51', .36, .66)
  const steel = surface('#acb0b7', .27, .8)
  const oak = surface('#6a2b21', .4)
  const leather = surface('#852238', .54)
  const bulb = lit('#ffbb60', 3.5)
  let seed = 1206
  function random() {
    seed = Math.imul(seed, 1664525) + 1013904223 >>> 0
    return seed / 4294967296
  }
  function lit(color, power) {
    return new T.MeshBasicMaterial({color: new T.Color(color).multiplyScalar(power)})
  }
  function map(w,h,draw) {
    const canvas = document.createElement('canvas')
    canvas.width = w
    canvas.height = h
    draw(canvas.getContext('2d'),w,h)
    const texture = new T.CanvasTexture(canvas)
    texture.colorSpace = T.SRGBColorSpace
    texture.anisotropy = 8
    return texture
  }
  function disk(parent,m,r,h,x,y,z,n=24) {
    return part(parent,new T.CylinderGeometry(r,r,h,n),m,x,y,z)
  }
  function rod(parent,m,r,a,b,n=8) {
    const v = new T.Vector3(...a), u = new T.Vector3(...b)
    const mesh = disk(parent,m,r,u.distanceTo(v),1,1,1,n)
    mesh.position.lerpVectors(v,u,.5)
    mesh.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),u.sub(v).normalize())
    return mesh
  }
  function ring(parent,m,r,t,x,y,z) {
    const o = part(parent,new T.TorusGeometry(r,t,6,36),m,x,y,z)
    o.rotation.x = PI/2
    return o
  }
  function card(parent,m,w,h,x,y,z,angle=0) {
    const o = part(parent,new T.PlaneGeometry(w,h),m,x,y,z)
    o.rotation.y = angle
    o.castShadow = false
    return o
  }
  function light(color,intensity,range,x,y,z) {
    const o = new T.PointLight(color,intensity,range,2)
    o.position.set(x,y,z)
    root.add(o)
    return o
  }
  const halo = map(128,128,c=>{
    const g = c.createRadialGradient(64,64,0,64,64,64)
    for (const [at,a] of [[0,1],[.16,.65],[.56,.13],[1,0]]) g.addColorStop(at,'rgba(255,255,255,'+a+')')
    c.fillStyle=g; c.fillRect(0,0,128,128)
  })
  function glow(color,power) {
    return new T.MeshBasicMaterial({map:halo,transparent:true,depthWrite:false,
      color:new T.Color(color).multiplyScalar(power),blending:T.AdditiveBlending})
  }
  const honey = glow('#ff9039',1.8)
  const shadow = new T.MeshBasicMaterial({map:halo,color:0,transparent:true,depthWrite:false,opacity:.94})
  function pool(parent,m,w,h,x,y,z) {
    const o = card(parent,m,w,h,x,y,z)
    o.rotation.x = -PI/2
    o.receiveShadow = false
    return o
  }

  // Mortar, chipped edges, and a small variation in each fired brick.
  const brick = surface('#ffffff',.95)
  brick.map=map(1536,768,(c,w,h)=>{
    c.fillStyle='#6a5149'; c.fillRect(0,0,w,h)
    for (let j=0;j<24;j++) for (let i=-1;i<16;i++) {
      const x=i*96+(j%2)*48+2,y=j*32+2
      c.fillStyle='hsl('+(5+random()*14)+' 47% '+(21+random()*17)+'%)'
      c.beginPath();c.roundRect(x,y,91+random()*2,27+random()*2,2+random()*3);c.fill()
      c.fillStyle='#ffb68848';c.fillRect(x+2,y,88,1.8)
      c.fillStyle='#210c0899';c.fillRect(x+2,y+26,90,2)
    }
    for(let i=0;i<110000;i++){
      c.fillStyle=random()<.55?'#13080633':'#ffdebf22'
      c.fillRect(random()*w,random()*h,random()*5,random()*3)
    }
  })
  brick.map.wrapS=brick.map.wrapT=T.RepeatWrapping
  brick.map.repeat.set(2,2)
  card(hall,brick,7.6,3.65,1.8,.675,-4.95)
  card(hall,brick,7.6,3.65,1.8,.675,4.75,PI)
  card(hall,brick,9.7,3.65,-2,.675,-.1,PI/2)
  card(hall,brick,9.7,3.65,5.6,.675,-.1,-PI/2)
  box(hall,ink,7.6,.05,9.7,1.8,floor-.025,-.1).castShadow=false
  card(hall,ink,7.6,9.7,1.8,2.5,-.1).rotation.x=PI/2
  for (let z=-4.6;z<4.7;z+=1.4) {
    box(hall,ink,7.6,.16,.12,1.8,2.41,z).castShadow=false
  }
  const boards=surface('#ffffff',.5)
  boards.map=map(1024,2048,(c,w,h)=>{
    for(let j=0;j<16;j++) {
      c.fillStyle='hsl('+(17+random()*8)+' 42% '+(22+random()*8)+'%)'
      c.fillRect(j*64,0,64,h)
      for(let i=0;i<180;i++){
        c.fillStyle=random()<.5?'#1e0a0638':'#f7a36a2a'
        c.fillRect(j*64+random()*62,random()*h,random()*1.7,random()*380)
      }
      c.fillStyle='#201010';c.fillRect(j*64,0,2,h)
      for(let y=120+random()*660;y<h;y+=770) {
        c.fillRect(j*64,y,64,2)
        for(const x of [10,54])c.fillRect(j*64+x,y+6,2,2)
      }
    }
  })
  box(hall,oak,2.18,1.14,4.6,-.91,-.58,0)
  const stage=card(hall,boards,2.18,4.6,-.91,0,0)
  stage.rotation.x=-PI/2
  for(let k=0;k<46;k++) box(hall,ink,.015,1.04,.012,.184,-.60,k*.1-2.25)
  for (const y of [-.027,-.102,-1.04]) box(hall,brass,.018,.012,4.60,.19,y,0)
  for (let i=-9;i<=9;i++){
    rod(hall,brass,.029,[.18,-.065,i*.24],[.20,-.065,i*.24])
    rod(hall,bulb,.016,[.20,-.065,i*.24],[.208,-.065,i*.24])
  }
  // The velvet is pleated geometry, with deep crimson light grazing its ribs.
  const velvet=surface('#a20923',.95)
  velvet.sheen=.7;velvet.sheenColor.set('#ec2342')
  function drape(z,width,side) {
    const g = new T.PlaneGeometry(width,2.55,Math.ceil(width*100),24)
    const pos=g.attributes.position
    for(let i=0;i<pos.count;i++) {
      const v=(pos.getY(i)+1.275)/2.55
      const u=pos.getX(i)
      const gather=side ? sin(v*PI)*.19 : 0
      const phase=(u+z)*27+sin(9*u+v)*.52+gather*4
      pos.setXYZ(i,u*(1-gather)+side*gather,.005*cos(phase)+pos.getY(i),.048*cos(phase)+.013*sin(phase*2)+.032*sin(phase*.32))
    }
    g.computeVertexNormals()
    const cloth=part(hall,g,velvet,side? -1.61:-1.88,1.265,z)
    cloth.rotation.y=PI/2
  }
  drape(0,4.7,0)
  for (const side of [-1,1]) {
    drape(side*1.9,.72,-side)
    for (const h of [.93,.97]) rod(hall,brass,.015,[-1.51,h,side*1.8],[-1.51,h,side*2.34])
  }
  light('#ff1836',2.3,3.5,-1.28,.42,-1.38)
  light('#ff2142',1.9,3.5,-1.28,.46,1.36)
  // A bent-tube marquee. The two strokes have separate hot cores and halos.
  function marquee(c,w,h){
    c.lineJoin=c.lineCap='round'
    c.textAlign='center'
    function neon(line,color) {
      for(const [blur,width,stroke] of [[52,15,color],[22,11,color],[6,5,'#fff5d7']]){
        c.shadowColor=color;c.shadowBlur=blur;c.lineWidth=width;c.strokeStyle=stroke
        line()
      }
    }
    neon(()=>{
      c.beginPath()
      c.moveTo(465,120);c.lineTo(124,120);c.quadraticCurveTo(70,120,70,174);c.lineTo(70,457)
      c.quadraticCurveTo(70,510,120,510);c.lineTo(510,510);c.lineTo(535,566);c.lineTo(588,510)
      c.lineTo(w-124,510);c.quadraticCurveTo(w-70,510,w-70,457);c.lineTo(w-70,174)
      c.quadraticCurveTo(w-70,120,w-124,120);c.lineTo(w-465,120);c.stroke()
    },'#ff265b')
    c.font='700 102px sans-serif'
    neon(()=>c.strokeText('THE',w/2,152),'#ffac4a')
    c.font='900 215px sans-serif'
    neon(()=>c.strokeText('LOW CEILING',w/2,394,w-305),'#ff6e32')
  }
  const title=new T.MeshBasicMaterial({map:map(1536,620,marquee),transparent:true,depthWrite:false,color:new T.Color(1.33,1.33,1.33)})
  card(hall,title,1.69,.682,-1.485,.80,-.64,PI/2-.23)
  // The back bar is visible over the audience and through the lamp camera.
  box(hall,oak,4.55,1,.60,2.625,floor+.5,-4.62)
  box(hall,ink,4.60,.065,.69,2.625,-.118,-4.645)
  box(hall,brass,4.6,.014,.018,2.625,-.14,-4.29)
  rod(hall,brass,.022,[.45,-.93,-4.14],[4.8,-.93,-4.14])
  const bottles=['#21715a','#9d481e','#492546','#cc8e42','#31667b'].map(color=>surface(color,.18,.13))
  const linen=surface('#ffdfa8')
  for (let i=0;i<3;i++){
    const y=.12+.395*i
    box(hall,oak,4.27,.034,.21,2.66,y,-4.83)
    box(hall,bulb,4.25,.014,.015,2.66,y-.02,-4.742)
    for(let k=0;k<29;k++){
      if(random()<.15)continue
      const x=.64+.143*k,m=bottles[Math.floor(random()*bottles.length)],h=.14+.078*random()
      disk(hall,m,.041,h,x,y+.02+h/2,-4.80,10)
      disk(hall,m,.019,.082,x,y+h+.061,-4.80,10)
      disk(hall,linen,.042,.057,x,y+.11,-4.80,10)
    }
  }
  for (const x of [1,2.65,4.3]){
    rod(hall,ink,.008,[x,2.5,-4],[x,1.4,-4])
    part(hall,new T.CylinderGeometry(.045,.19,.16,20),ink,x,1.32,-4)
    disk(hall,bulb,.165,.015,x,1.235,-4)
    card(hall,honey,.65,.48,x,1.2,-3.99)
  }
  light('#ff8943',6.5,4,2.42,1,-3.88)
  const rim=new T.DirectionalLight('#ffaf7b',.45)
  rim.position.set(-3,2,-2)
  root.add(rim)
  const fill=new T.HemisphereLight('#ffc6ad','#6b4761',.18)
  root.add(fill)
  // Six pools of candlelight and low bentwood chairs. Keep seat IDs stable:
  // the scene uses these positions for the six guests the lamp can meet.
  const seats=[]
  const tea=surface('#842c1b',.22,.38)
  const flame=lit('#ffda80',5)
  const candleLights=[]
  for(let table=0;table<6;table++){
    const tx=table<3?1.42:3.44, tz=[-2.35,-.30,1.75][table%3]
    disk(hall,ink,.25,.04,tx,floor+.02,tz)
    disk(hall,brass,.043,.68,tx,floor+.37,tz)
    disk(hall,oak,.41,.048,tx,-.454,tz,40)
    ring(hall,brass,.405,.006,tx,-.435,tz)
    pool(hall,shadow,1.7,1.7,tx,floor+.001,tz)
    disk(hall,brass,.059,.02,tx,-.42,tz)
    disk(hall,bulb,.048,.092,tx,-.37,tz)
    part(hall,new T.SphereGeometry(.014,8,6),flame,tx,-.303,tz).scale.y=1.65
    card(hall,honey,.55,.56,tx,-.31,tz)
    candleLights.push(light('#ffac56',.60,1.54,tx,-.22,tz))
    for(let index=0;index<5;index++){
      const a=(index-2)*PI/3
      const x=tx+.70*cos(a),z=tz+.70*sin(a)
      const aim=atan2(-.42-x,-.10-z), turn=atan2(-cos(a),-sin(a))-aim
      const yaw=aim+.35*atan2(sin(turn),cos(turn))
      seats.push({table,index,x,y:floor,z,yaw})
      const chair=new T.Group()
      chair.position.set(x,floor,z)
      chair.rotation.y=yaw
      hall.add(chair)
      disk(chair,leather,.198,.062,0,.419,0)
      ring(chair,brass,.194,.004,0,.412,0)
      for(const dx of [-1,1]) {
        for(const dz of [-1,1])rod(chair,ink,.017,[dx*.151,0,dz*.15],[dx*.113,.405,dz*.113])
        rod(chair,oak,.021,[dx*.139,.385,-.132],[dx*.157,.79,-.204])
      }
      box(chair,oak,.358,.106,.042,0,.76,-.201,.014)
      pool(chair,shadow,.71,.61,0,.001,0)
      const dx=tx+.298*cos(a+.13),dz=tz+.298*sin(a+.13)
      disk(hall,linen,.057,.002,dx,-.428,dz,12)
      disk(hall,tea,.035,.088,dx,-.383,dz,12)
      ring(hall,brass,.034,.002,dx,-.338,dz)
    }
  }
  // Posters printed in two inks above a timber dado. The same house mark
  // appears on the back of the room in the performer's view.
  function bill(title,accent,index) {
    return new T.MeshBasicMaterial({map:map(384,544,(c,w,h)=>{
      c.fillStyle='#e9c58b';c.fillRect(0,0,w,h)
      c.fillStyle=accent;c.fillRect(10,10,w-20,h-20)
      c.fillStyle='#fff2c5';c.textAlign='center';c.font='bold 24px sans-serif'
      c.fillText('T H E   L O W   C E I L I N G',192,55,312)
      c.font='900 82px sans-serif';c.fillText(title,192,150,334)
      c.save();c.translate(192,300);c.rotate(index%2?.24:-.21)
      c.beginPath();c.arc(0,0,109,0,2*PI);c.fill()
      c.strokeStyle=accent;c.lineWidth=15;c.lineCap='round'
      c.beginPath();c.moveTo(-40,-36);c.lineTo(-40,-20);c.moveTo(40,-36);c.lineTo(40,-20)
      c.moveTo(-55,20);c.bezierCurveTo(-30,80,30,80,55,20);c.stroke()
      c.restore();c.font='bold 32px sans-serif';c.fillText('LIVE   /   10 PM',192,487)
    }),color:new T.Color(.64,.52,.41)})
  }
  const posters=['OPEN MIC','IMPROV','LATE SET'].map((title,i)=>bill(title,['#a92e20','#225559','#782643'][i],i))
  for(let i=0;i<3;i++){
    const z=-2.82-.63*i
    box(hall,ink,.046,.823,.59,-1.963,.44,z)
    card(hall,posters[i],.54,.77,-1.935,.44,z,PI/2)
    box(hall,ink,.046,.823,.59,5.56,.55,-.9+i*.7)
    card(hall,posters[i],.54,.77,5.53,.55,-.9+i*.7,-PI/2)
  }
  for(const x of [-1.96,5.56]) {
    box(hall,oak,.06,1.04,9.7,x,-.63,-.1)
    box(hall,brass,.08,.018,9.7,x,-.108,-.1)
  }
  for(const z of [-4.90,4.70]){
    box(hall,oak,7.50,1.04,.06,1.8,-.63,z)
    box(hall,brass,7.50,.018,.08,1.8,-.108,z)
  }
  box(hall,ink,1.04,2.23,.061,-.85,-.035,-4.87)
  box(hall,oak,.922,2.12,.06,-.85,-.09,-4.82)
  box(hall,brass,.164,.037,.063,-.55,-.16,-4.76)
  const exit=map(448,112,c=>{
    c.fillStyle='#031c16';c.fillRect(0,0,448,112)
    c.fillStyle='#92ffe3';c.font='bold 78px sans-serif';c.textAlign='center';c.fillText('←  EXIT',224,84)
  })
  card(hall,new T.MeshBasicMaterial({map:exit}),.56,.14,-.85,1.24,-4.79)
  light('#ff9652',1.42,2.8,-1.14,1.26,-3.19)
  light('#36a0af',1.64,3.2,4.86,.9,-.55)
  // A little condenser haze in the spotlight, fading smoothly at its edge.
  const source=new T.Vector3(.64,2.43,.56), target=new T.Vector3(-.47,0,-.09)
  const aim=target.clone().sub(source).normalize()
  const tube=new T.ConeGeometry(.99,3.65,48,1,true)
  const beam=new T.ShaderMaterial({
    transparent:true,depthWrite:false,blending:T.AdditiveBlending,
    vertexShader:`varying vec3 normalV,eye; varying float height;
      void main(){vec4 p=modelViewMatrix*vec4(position,1.);
        height=(modelMatrix*vec4(position,1.)).y;eye=-p.xyz;normalV=normalMatrix*normal;gl_Position=projectionMatrix*p;}`,
    fragmentShader:`varying vec3 normalV,eye; varying float height;
      void main(){float a=max(0.,dot(normalize(normalV),normalize(eye)));
        gl_FragColor=vec4(1.,.77,.46,.029*a*smoothstep(.0,.31,height));}`,
  })
  const shaft=new T.Mesh(tube,beam)
  shaft.quaternion.setFromUnitVectors(new T.Vector3(0,-1,0),aim)
  shaft.position.copy(source).addScaledVector(aim,1.825)
  root.add(shaft)
  // Static grounding for the lamp mount. All three movable bodies cast
  // their own shadows from the spotlight as they tip or slide.
  pool(hall,shadow,.37,.29,-.42,.001,-.1)
  merge(hall)
  // Each loose prop has exactly one direct pivot, in the simulator's coordinates.
  function loose(id,draw) {
    const body=world.loose.find(b=>b.id===id)
    if(!body)throw new Error('Missing comedy-club body '+id)
    const pivot=new T.Group(), model=new T.Group()
    draw(model)
    const bounds=new T.Box3().setFromObject(model,true)
    model.scale.fromArray(body.size).divide(bounds.getSize(new T.Vector3()))
    model.position.copy(bounds.getCenter(new T.Vector3())).multiply(model.scale).negate()
    pivot.name=id
    pivot.add(model)
    pivot.position.fromArray(body.position)
    pivot.quaternion.fromArray(body.quaternion??[0,0,0,1])
    root.add(pivot)
  }
  loose('stool',g=>{
    disk(g,oak,.17,.048,0,.467,0,40)
    disk(g,leather,.164,.035,0,.49,0,40)
    ring(g,brass,.166,.005,0,.484,0)
    for(let i=0;i<4;i++){
      const a=PI*(i+.5)/2
      rod(g,oak,.021,[.145*cos(a),.001,.145*sin(a)],[.094*cos(a),.46,.094*sin(a)],12)
      disk(g,brass,.022,.04,.145*cos(a),.02,.145*sin(a))
    }
    ring(g,brass,.129,.008,0,.175,0)
  })
  loose('glass',g=>{
    const glass=surface('#d3f6ff',.1,.18)
    glass.transparent=true; glass.opacity=.29; glass.depthWrite=false
    const water=surface('#88c8df',.16,.15)
    water.transparent=true; water.opacity=.67
    disk(g,water,.036,.068,0,.044,0,32).castShadow=false
    disk(g,glass,.04,.114,0,.057,0,32).castShadow=false
    for(const y of [.006,.078,.113])ring(g,steel,.039,.0017,0,y,0)
    for(let i=0;i<10;i++){
      const a=i*PI/5
      rod(g,glass,.003,[.038*cos(a),.01,.038*sin(a)],[.038*cos(a),.067,.038*sin(a)])
    }
  })
  loose('mic-stand',g=>{
    disk(g,ink,.0475,.011,0,.0055,0,36)
    ring(g,steel,.043,.002,0,.011,0)
    disk(g,steel,.005,.287,0,.155,0)
    disk(g,ink,.009,.031,0,.162,0)
    disk(g,brass,.009,.007,0,.177,0)
    rod(g,ink,.013,[-.032,.308,0],[.042,.277,0],16)
    const grille=surface('#8c8b89',.4,.68)
    part(g,new T.SphereGeometry(.022,20,14),grille,-.031,.309,0)
    for(let i=-3;i<=3;i++)ring(g,ink,Math.sqrt(.022**2-(i*.005)**2),.00065,-.031,.309+i*.005,0)
    rod(g,brass,.014,[-.009,.298,0],[-.004,.296,0])
  })
  const contacts=world.loose.map(body=>{
    const pivot=root.getObjectByName(body.id)
    const [w,,d]=body.size
    const shade=pool(root,shadow,w*1.7,d*1.7,0,.0008,0)
    return {pivot,shade,height:body.size[1]}
  })
  const crowd=await makeCrowd(ctx,seats)
  root.add(crowd.root)
  ctx.kit.decor?.(root)
  if(new URLSearchParams(location.search).has('checkRoom')){
    ctx.renderer.domElement.dataset.roomGeometry=JSON.stringify({
      frame:{units:'m',up:'+Y',front:'+Z',origin:'stage top at y=0',anchor:'centre'},
      solids:[...world.solids,...world.loose].map(b=>({...b,part:b.id,turn:T.MathUtils.radToDeg(
        new T.Euler().setFromQuaternion(new T.Quaternion().fromArray(b.quaternion??[0,0,0,1]),'YXZ').y)})),
      missing:[],changes:[],
    })
  }
  // A dimmer controlled by the performer's face leaves the hard white key intact.
  const tints={
    warm:'#ff8c00', white:'#fffcb8', orange:'#ff5700', yellow:'#ffcc00',
    blue:'#0038ff', cyan:'#00e6ff', green:'#00ff1f', red:'#ff0000',
    purple:'#9e00ff', pink:'#ff386b',
  }
  const bounce=light('#ffe1bc',.14,1.18,-.23,.21,.01)
  const face=glow('#ffe1bc',.21)
  pool(root,face,.89,.72,-.24,.002,-.01)
  return {
    root,sky:'#140e17',exposure:1,
    view:{back:3.12,up:-.24,overview:{x:.31,z:-.10,azimuth:.52,down:1.225}},
    sun:{color:'#ffe2b9',intensity:7.5,position:[.64,2.43,.56],target:[-.47,0,-.09],angle:.265,penumbra:.13},
    topics:[...new Set(['light/state','light/drawn',...(crowd.topics??[])])],
    onTopic(topic,msg){
      if(topic==='light/state'||topic==='light/drawn'){
        if(!msg)return
        const shade=tints[msg.colour]??tints.white
        const power=msg.on===false?0:Math.min(5,Math.max(0,Number(msg.level)||0))
        bounce.color.set(shade)
        bounce.intensity=power*.115
        face.color.copy(bounce.color).multiplyScalar(power*.095)
      }else crowd.onTopic?.(topic,msg)
    },
    update(t,dt){
      ctx.scene.environmentIntensity=.052
      for(const {pivot,shade,height} of contacts){
        const {x,y,z}=pivot.position
        shade.visible=x<.14&&x>-1.9&&Math.abs(z)<2.2&&y>0&&y<height*.75
        shade.position.set(x,.0008,z)
      }
      crowd.update(t,dt)
    },
    quality(level){
      candleLights.forEach((l,i)=>l.visible=level!=='low'||i<3)
      crowd.quality?.(level)
    },
    dispose(){crowd.dispose();release(root)},
  }
}
