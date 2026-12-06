// Current organizer-format authoring callback. Earlier release builder is preserved.
import fs from 'node:fs/promises';
import {build as base} from './build-v7.mjs';
import {build as visual} from '../visual-v8-20261206/build.mjs';
import {build as clarity} from '../clarity-v9-20261206/build.mjs';
const R='/Users/earther/Desktop/Gauntlet-SEC';
const claritySlides=new Set([2,3,5,6,7,9,10]);
const visualSlides=new Set([8]);
export async function build({presentation,input}) {
 const selected=input.slides??Array.from({length:input.end-input.start+1},(_,i)=>input.start+i);
 for(const n of selected.filter(n=>!visualSlides.has(n)&&!claritySlides.has(n)))await base({presentation,input:{start:n,end:n}});
 const changed=selected.filter(n=>visualSlides.has(n));
 if(changed.length)await visual({presentation,input:{slides:changed}});
 const clarified=selected.filter(n=>claritySlides.has(n));
 if(clarified.length)await clarity({presentation,input:{slides:clarified}});
 await fs.writeFile(R+'/submission/organizer-format-20261206/deck-current.json',JSON.stringify(presentation.toProto(),null,2));
 await fs.copyFile(R+'/submission/clarity-v9-20261206/links.json',R+'/submission/organizer-format-20261206/links.json');
 return {slides:presentation.slides.items.length,updated:selected,visual_version:9};
}
