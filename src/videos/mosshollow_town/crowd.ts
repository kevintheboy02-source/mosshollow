import * as T from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { INK, toonFromBaked } from "./mats";

export type Resident = { x: number; z: number; yaw: number; size: number; phase: number; tint: string; clip: "Walk" | "Idle" };

export async function loadCrowd(url: string, capacity: number, lodDistance = 5) {
  const asset = await new GLTFLoader().loadAsync(url);
  const group = new T.Group();
  const mixer = new T.AnimationMixer(asset.scene);
  const ink = new T.MeshBasicMaterial({color: INK, side: T.BackSide});
  ink.onBeforeCompile = shader => {
    shader.vertexShader = shader.vertexShader.replace("#include <project_vertex>",
      "transformed += normal * 0.0032;\n#include <project_vertex>");
  };
  const parts: { mesh: T.SkinnedMesh; joint: number; body: T.InstancedMesh; hull: T.InstancedMesh; fine: boolean }[] = [];
  const materials = new Map<T.MeshStandardMaterial,T.MeshToonMaterial>();
  asset.scene.traverse(obj => {
    const mesh = obj as T.SkinnedMesh;
    if (!mesh.isSkinnedMesh) return;
    const source = mesh.material as T.MeshStandardMaterial;
    if (!materials.has(source)) materials.set(source,toonFromBaked(source));
    const make = (mat: T.Material) => {
      const batch = new T.InstancedMesh(mesh.geometry,mat,capacity);
      batch.count = 0;
      batch.frustumCulled = false;
      group.add(batch);
      return batch;
    };
    const {skinIndex,skinWeight} = mesh.geometry.attributes;
    const joint = skinIndex.getX(0);
    for (let v=0; v<skinIndex.count; v++) {
      if (skinIndex.getX(v)!==joint || skinWeight.getX(v)<.999) throw Error("Crowd parts require a rigid joint: "+mesh.name);
    }
    parts.push({mesh,joint,body:make(materials.get(source)!),hull:make(ink),fine:!!mesh.userData.farDetail});
  });
  // Sample the GLB once. Every resident shares the pose table and atlas.
  const samples = 24;
  const poses = new Map<string,T.Matrix4[][]>();
  for (const name of ["Idle","Walk"]) {
    const clip = T.AnimationClip.findByName(asset.animations,name);
    if (!clip) throw Error("Missing crowd clip "+name);
    const action = mixer.clipAction(clip).play();
    const frames = Array.from({length:samples},(_,i)=>{
      mixer.setTime(clip.duration*i/samples);
      asset.scene.updateMatrixWorld(true);
      return parts.map(({mesh,joint})=>mesh.matrixWorld.clone().multiply(mesh.bindMatrixInverse)
        .multiply(mesh.skeleton.bones[joint].matrixWorld).multiply(mesh.skeleton.boneInverses[joint]).multiply(mesh.bindMatrix));
    });
    poses.set(name,frames);
    action.stop();
  }
  const transform = new T.Object3D(), result = new T.Matrix4(), color = new T.Color();
  function update(seconds: number, residents: Resident[], camera: T.Vector3) {
    if (residents.length>capacity) throw Error("Crowd capacity exceeded");
    for (const p of parts) p.body.count = p.hull.count = 0;
    for (const r of residents) {
      transform.position.set(r.x,0,r.z);
      transform.rotation.y=r.yaw;
      transform.scale.setScalar(r.size);
      transform.updateMatrix();
      const far = transform.position.distanceTo(camera)>lodDistance;
      const phase = T.MathUtils.euclideanModulo(seconds+r.phase,1);
      const pose = poses.get(r.clip)![Math.floor(phase*samples)];
      color.set(r.tint);
      parts.forEach(({mesh,body,hull,fine},k)=>{
        if (far && fine) return;
        const index=body.count++;
        result.multiplyMatrices(transform.matrix,pose[k]);
        body.setMatrixAt(index,result);
        body.setColorAt(index,color);
        if (!far) hull.setMatrixAt(hull.count++,result);
        if (mesh.morphTargetInfluences && mesh.morphTargetDictionary?.Blink !== undefined) {
          const blink=T.MathUtils.euclideanModulo(seconds+r.phase*3,3.1);
          mesh.morphTargetInfluences[mesh.morphTargetDictionary.Blink]=Math.max(0,1-Math.abs(blink-.10)/.09);
          // Three allocates the morph texture from the current count on first use.
          for (const batch of far?[body]:[body,hull]) {
            const count=batch.count;
            batch.count=capacity;
            batch.setMorphAt(count-1,mesh);
            batch.count=count;
          }
        }
      });
    }
    for (const {body,hull} of parts) for (const batch of [body,hull]) {
      batch.instanceMatrix.needsUpdate=true;
      if (batch.instanceColor) batch.instanceColor.needsUpdate=true;
      if (batch.morphTexture) batch.morphTexture.needsUpdate=true;
    }
  }
  function dispose() {
    mixer.uncacheRoot(asset.scene);
    const textures=new Set<T.Texture>();
    for (const m of materials.keys()) for (const v of Object.values(m)) if (v instanceof T.Texture) textures.add(v);
    for (const p of parts) {p.body.dispose(); p.hull.dispose(); p.mesh.geometry.dispose();}
    for (const [source,mat] of materials) {source.dispose(); mat.dispose();}
    textures.forEach(t=>t.dispose());
    ink.dispose();
  }
  return { group,update,dispose };
}

