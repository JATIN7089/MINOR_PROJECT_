import React from 'react';
import {motion, useReducedMotion} from 'framer-motion';

/** A tiny, non-interactive companion; the containing button supplies its label. */
export function PetMascot({size = 40, speaking = false, animated = true}) {
  const reduce = useReducedMotion();
  const move = animated && !reduce;
  return <motion.div className="pet-mascot" data-speaking={speaking?'true':'false'} aria-hidden="true" style={{width:size,height:size}}
    animate={move ? {y:[0,-2,0]} : {y:0}}
    transition={move ? {duration:4.5,repeat:Infinity,ease:'easeInOut'} : {duration:0}}>
    <svg viewBox="0 0 64 64" fill="none" width="100%" height="100%">
      <path className="pet-antenna-line" d="M32 12V8" strokeWidth="2.4" strokeLinecap="round"/>
      <motion.circle className="pet-antenna-dot" cx="32" cy="6.5" r="2.8"
        animate={move ? {opacity:[.72,1,.72]} : {opacity:1}} transition={{duration:3,repeat:Infinity}}/>
      <path className="pet-ear" d="M15.8 22.3 13.5 13.5c-.5-1.9 1.4-3.2 3-2.1l9.1 6.2M48.2 22.3l2.3-8.8c.5-1.9-1.4-3.2-3-2.1l-9.1 6.2" strokeWidth="2" strokeLinejoin="round"/>
      <rect className="pet-face" x="10" y="17" width="44" height="37" rx="16" strokeWidth="2"/>
      <rect className="pet-visor" x="16" y="24" width="32" height="21" rx="10"/>
      <motion.g animate={move ? {x:[0,1,1,-.8,0]} : {x:0}}
        transition={move ? {duration:7,repeat:Infinity,ease:'easeInOut',times:[0,.25,.48,.75,1]} : {duration:0}}>
        <motion.g style={{transformOrigin:'32px 33px'}}
          animate={move ? {scaleY:[1,1,.13,1,1]} : {scaleY:1}}
          transition={move ? {duration:5.8,repeat:Infinity,times:[0,.83,.85,.88,1]} : {duration:0}}>
          <ellipse className="pet-eye" cx="25" cy="32.5" rx="2.5" ry="3.3"/>
          <ellipse className="pet-eye" cx="39" cy="32.5" rx="2.5" ry="3.3"/>
          <circle className="pet-eye-glint" cx="25.6" cy="31.5" r=".65"/>
          <circle className="pet-eye-glint" cx="39.6" cy="31.5" r=".65"/>
        </motion.g>
      </motion.g>
      <motion.ellipse className="pet-mouth" cx="32" cy="40" rx="2.4" ry="1.1" style={{transformOrigin:'32px 40px'}}
        animate={speaking && !reduce ? {scaleY:[.7,2.1,.7,1.6,.7]} : {scaleY:1}}
        transition={speaking && !reduce ? {duration:.8,repeat:Infinity,ease:'easeInOut'} : {duration:0}}/>
      <circle className="pet-cheek" cx="20" cy="39" r="2"/><circle className="pet-cheek" cx="44" cy="39" r="2"/>
    </svg>
  </motion.div>;
}

const particles = [
  {x:'18%',y:'24%',size:4,delay:0},{x:'39%',y:'62%',size:3,delay:.8},
  {x:'62%',y:'19%',size:3,delay:1.7},{x:'77%',y:'59%',size:5,delay:1.1},
  {x:'91%',y:'32%',size:3,delay:2.2},{x:'54%',y:'85%',size:2,delay:.4},
];
export function AmbientParticles({className=''}) {
  const reduce = useReducedMotion();
  return <div className={`ambient-particles ${className}`} aria-hidden="true">
    {particles.map((p,i)=><motion.span key={i} style={{left:p.x,top:p.y,width:p.size,height:p.size}}
      animate={reduce ? {opacity:.45} : {y:[0,-7,0],opacity:[.22,.55,.22]}}
      transition={reduce ? {duration:0} : {duration:5+i*.4,delay:p.delay,repeat:Infinity,ease:'easeInOut'}}/>)}
    <motion.div className="ambient-outline" animate={reduce ? {rotate:0} : {rotate:[0,12,0]}}
      transition={reduce ? {duration:0} : {duration:15,repeat:Infinity,ease:'easeInOut'}}/>
  </div>;
}
