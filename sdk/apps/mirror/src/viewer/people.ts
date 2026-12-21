// The sim's people, drawn in the room: a guest walks in from the door to the desk, talks to the lamp, looks at whom
// they speak to, and leaves. They follow the sim's own record of them (sim/stage: each person's spot, pose, look,
// speech and walk; sim/scene: the place's floor), each one of the CC0 characters (looks.ts) in their own colour, posed
// by Mirror's person (person.ts) unseen and copied onto them (retarget.ts); Mirror's person itself if one can't load.
import * as T from 'three';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { characterModel, personModel, place, type Action } from './person';
import { bodyOf, castOf, dress, lookOf, wear, type Body } from './looks';
import { retarget } from './retarget';

/** A person as sim/stage gives them: `at` and a walk's ends are [x, z, heading in degrees] from the lamp. */
export interface StagePerson {
  id: string; name?: string; colour?: string; appearance?: string; pose?: string; look?: string; speaking?: boolean;
  at: number[] | string; move?: { from: number[]; to: number[]; t0: number; takes: number };
}
export interface Stage {
  replay?: boolean; scene?: string; elapsed_s?: number; playing?: boolean; paused?: boolean; speed?: number; people?: StagePerson[];
}

// The sim's poses, as Mirror's person can show them.
const ACTIONS: Record<string, Action> = {
  sit: 'sit', type: 'type', lean: 'lean', stand: 'stand', walk: 'walk', wave: 'wave', look: 'look', read: 'sit',
  write: 'type', laugh: 'talk', toast: 'wave', clap: 'wave',
};
const RAD = Math.PI / 180;
const LAMP = new T.Vector3(-0.42, 0.3, -0.1);   // (the lamp's head, on the desk at DESK_POSITION)

interface Figure {
  model: T.Group; body: ReturnType<typeof place>; seen: StagePerson; heading: number; head: T.Object3D;
  copy?: () => void;   // (a character: takes the pose of the unseen person who acts it)
  file?: string;   // (which character)
  fade: number; leaving: boolean; seated?: boolean; materials: { material: T.Material; transparent: boolean; depthWrite: boolean; opacity: number }[];
}

export class People {
  private figures = new Map<string, Figure>();
  private loads = new Set<string>();   // (people whose model is on its way: one load a person)
  private looks = new Map<string, string>();   // (each person's appearance, from sim/scene)
  private cast = new Map<string, Body>();   // (each of the place's people's character, from sim/scene: no two alike)
  private room = 0;   // (counts room changes: a load that finishes in another room is dropped)
  private stage: Stage = {};
  private got = 0;
  private floor = -0.75;
  private loading?: Promise<T.Group>;
  private gone = false;

  private readonly scene: T.Scene;
  private readonly renderer: T.WebGLRenderer;
  constructor(scene: T.Scene, renderer: T.WebGLRenderer) {
    this.scene = scene;
    this.renderer = renderer;
  }

  /** sim/scene: the place's floor (its people stand on it). */
  place(message: unknown) {
    const floor = (message as { place?: { floor?: number } })?.place?.floor;
    if (typeof floor === 'number') this.floor = floor;
    const people = (message as { place?: { people?: { id?: string; appearance?: string }[] } })?.place?.people;
    if (Array.isArray(people)) {
      this.looks = new Map(people.flatMap(p => p?.id && p.appearance ? [[p.id, p.appearance] as [string, string]] : []));
      this.cast = castOf(people.flatMap(p => p?.id ? [{ id: p.id, appearance: p.appearance }] : []));
    }
  }

  /** sim/stage: who is in the room now, and what each is doing. */
  follow(message: unknown) {
    const stage = message as Stage;
    if (!stage || !Array.isArray(stage.people)) return;
    this.stage = stage;
    this.got = performance.now();
    const here = new Set<string>();
    for (const person of stage.people) {
      if (!person?.id || !Array.isArray(person.at) && !person.move) continue;
      here.add(person.id);
      const figure = this.figures.get(person.id);
      if (figure) {
        figure.seen = person;
        figure.leaving = false;
      } else if (!this.loads.has(person.id)) void this.add(person);
    }
    for (const [id, figure] of this.figures) if (!here.has(id)) figure.leaving = true;
  }

  /** An empty stage is ready too. Guests arriving later still fade in normally. */
  openingReady() {
    if (!this.stage.people || this.loads.size) return false;
    for (const figure of this.figures.values()) {
      if (!figure.leaving && figure.fade < 1) return false;
    }
    return true;
  }

  /** Room time now, between two sim/stage messages: the sim says it only when something changes. */
  private now() {
    const { elapsed_s = 0, playing = false, paused = false, speed = 1 } = this.stage;
    return elapsed_s + (playing && !paused ? (performance.now() - this.got) / 1000 * speed : 0);
  }

  private async add(person: StagePerson) {
    this.loads.add(person.id);
    const room = this.room;
    try {
      this.loading ??= personModel(this.renderer);
      const appearance = person.appearance ?? this.looks.get(person.id);
      // (their character in the place's cast; one it doesn't list gets one that no one here has, if there is one)
      const listed = appearance === this.looks.get(person.id) ? this.cast.get(person.id) : undefined;
      const look = listed ?? bodyOf(person.id, appearance, new Set([...this.figures.values()].flatMap(f => f.file ? [f.file] : [])));
      const [source, character] = await Promise.all([this.loading, characterModel(look.file).catch(error => {
        console.warn(`Could not load ${look.file}: Mirror's person stands in`, error);
        return undefined;
      })]);
      if (this.gone || room !== this.room || !this.loads.has(person.id)) return;
      // (the latest of them, if sim/stage moved them while their model loaded)
      person = this.stage.people?.find(p => p.id === person.id) ?? person;
      const actor = clone(source) as T.Group;
      let model = actor, copy: Figure['copy'];
      if (character) {
        try {
          // Their character, posed as the unseen person who acts it, as tall as their look asks.
          const shown = clone(character) as T.Group;
          const rig = retarget(actor, shown);
          shown.scale.set(rig.base * look.height * look.slim, rig.base * look.height, rig.base * look.height * look.slim);
          model = shown;
          copy = () => {
            shown.position.copy(actor.position);
            shown.quaternion.copy(actor.quaternion);
            rig.update();
          };
        } catch (error) {
          console.warn(`Could not pose ${look.file}: Mirror's person stands in`, error);
        }
      }
      const materials: Figure['materials'] = [];
      model.traverse(node => {
        if (!(node instanceof T.Mesh)) return;
        node.material = (node.material as T.Material).clone();
        const material = node.material as T.MeshStandardMaterial;
        materials.push({ material, transparent: material.transparent, depthWrite: material.depthWrite, opacity: material.opacity });
        node.frustumCulled = false;
        node.castShadow = node.receiveShadow = true;
      });
      // Their top in their own colour (as Mirror's cast list shows them); on Mirror's person, their skin, hair and build.
      if (copy) wear(model, look, person.colour);
      else for (const mesh of dress(model, lookOf(person.id, appearance), person.colour)) {
        const material = mesh.material as T.MeshStandardMaterial;
        materials.push({ material, transparent: false, depthWrite: true, opacity: 1 });
      }
      for (const { material } of materials) { material.transparent = true; material.opacity = 0; }
      model.name = `person-${person.id}`;
      const chair = new T.Object3D();
      const body = place(actor, chair, LAMP.clone(), true);
      const head = model.getObjectByName(copy ? 'Head' : 'head') ?? model;
      const figure: Figure = { model, body, copy, file: copy && look.file, seen: person, heading: 0, head, fade: 0, leaving: false, materials };
      const [x, z, heading] = this.where(person);
      figure.heading = heading;
      body.spot(new T.Vector3(x, this.floor, z), heading);
      this.act(figure, person, true);
      body.update(0);
      copy?.();
      this.scene.add(model);
      this.figures.set(person.id, figure);
      // (gone while it loaded: it fades out at once)
      if (!this.stage.people?.some(p => p.id === person.id)) figure.leaving = true;
    } catch (error) {
      console.warn('Could not draw a person', error);
    } finally {
      this.loads.delete(person.id);
    }
  }

  /** Where a person is now: walking, part of the way; else their spot. */
  private where(person: StagePerson): [number, number, number] {
    const { move } = person;
    if (move && Array.isArray(move.from) && Array.isArray(move.to)) {
      const f = T.MathUtils.clamp((this.now() - move.t0) / Math.max(0.1, move.takes), 0, 1);
      const x = move.from[0] + (move.to[0] - move.from[0]) * f, z = move.from[1] + (move.to[1] - move.from[1]) * f;
      // Heading the way they walk, then turning to the spot's own heading as they arrive.
      const way = Math.atan2(move.to[0] - move.from[0], move.to[1] - move.from[1]);
      return [x, z, f < 1 ? way : move.to[2] * RAD];
    }
    const at = person.at as number[];
    return [at[0], at[1], (at[2] ?? 0) * RAD];
  }

  private action(person: StagePerson): Action {
    const walking = person.move && (this.now() - person.move.t0) < person.move.takes;
    if (walking) return 'walk';
    const pose = ACTIONS[person.pose ?? 'stand'] ?? 'stand';
    if (person.speaking && pose !== 'type') return 'talk';
    return pose === 'walk' ? 'stand' : pose;
  }

  update(seconds: number) {
    const dt = this.stage.replay ? 1 : Math.min(0.1, Math.max(0, seconds));
    // Who is drawn, and where, for tests (as data-place says the room).
    const shown = [...this.figures].map(([id, f]) => `${id}@${f.model.position.x.toFixed(2)},${f.model.position.z.toFixed(2)}:${f.body.action}`).join(' ');
    if (this.renderer.domElement.dataset.people !== shown) this.renderer.domElement.dataset.people = shown;
    const taken: [number, number][] = [];
    for (const [id, figure] of this.figures) {
      const { seen, body, model } = figure;
      let [x, z, heading] = this.where(seen);
      // People the scene puts on one spot: each later one steps half a metre to their right, or their left, or a metre...
      for (const side of figure.leaving ? [] : [0, 0.5, -0.5, 1, -1]) {
        const at = [x - Math.cos(heading) * side, z + Math.sin(heading) * side];
        if (taken.some(([a, c]) => Math.hypot(a - at[0], c - at[1]) < 0.35)) continue;
        [x, z] = at;
        break;
      }
      if (!figure.leaving) taken.push([x, z]);
      // Turn the short way round, not in a snap.
      let turn = heading - figure.heading;
      turn = Math.atan2(Math.sin(turn), Math.cos(turn));
      figure.heading += turn * Math.min(1, dt * 6);
      body.spot(new T.Vector3(x, this.floor, z), figure.heading);
      this.act(figure, seen);
      body.lookAt(this.lookAt(seen));
      body.update(dt, this.stage.replay ? this.now() : undefined);
      figure.copy?.();
      figure.fade = T.MathUtils.clamp(figure.fade + (figure.leaving ? -dt : dt) / 0.6, 0, 1);
      // (fading in and out as they come and go; their own look once there: the hair keeps its own blending)
      for (const { material, transparent, depthWrite, opacity } of figure.materials) {
        material.opacity = opacity * figure.fade;
        material.transparent = transparent || figure.fade < 1;
        material.depthWrite = figure.fade < 1 ? figure.fade > 0.5 : depthWrite;
      }
      model.visible = figure.fade > 0;
      if (figure.leaving && figure.fade === 0) {
        this.drop(figure);
        this.figures.delete(id);
      }
    }
  }

  /** A person's action, on their feet or in a seat first: talking, waving and looking keep whichever they are. */
  private act(figure: Figure, person: StagePerson, first = false) {
    // (typing is at a desk for one who sits; one standing who "types" is on their phone, so stands on)
    const pose = person.pose ?? 'stand';
    const seated = ['sit', 'lean', 'read', 'write'].includes(pose) || (pose === 'type' && !!figure.seated);
    let action = this.action(person);
    if (action === 'type' && !seated) action = 'stand';
    if (this.stage.replay || first || seated !== figure.seated) {
      figure.seated = seated;
      if (['talk', 'wave', 'look'].includes(action)) figure.body.play(seated ? 'sit' : 'stand');
    }
    if (this.stage.replay || first || action !== figure.body.action) figure.body.play(action);
  }

  /** Whom a person looks at: the lamp, another person's head, or ahead. */
  private lookAt(person: StagePerson) {
    const look = person.look;
    if (!look || look === 'lamp') return person.speaking || look === 'lamp' ? LAMP : null;
    const other = this.figures.get(look);
    return other ? other.head.getWorldPosition(new T.Vector3()) : null;
  }

  /** Where a bubble about someone goes (ActionBubbles.tsx): over their head, or over the lamp's for none; null for a
      person not in the room. */
  over(id: string | null): T.Vector3 | null {
    if (!id) return LAMP.clone().add(new T.Vector3(0, 0.3, 0));
    const figure = this.figures.get(id);
    return figure && !figure.leaving ? figure.head.getWorldPosition(new T.Vector3()).add(new T.Vector3(0, 0.34, 0)) : null;
  }

  /** Where each person is going to stand ([x, z]): the camera keeps out of their way (stage.ts company). */
  spots(): [number, number][] {
    return (this.stage.people ?? []).flatMap(person => {
      const at = person.move?.to ?? person.at;
      return Array.isArray(at) ? [[at[0], at[1]] as [number, number]] : [];
    });
  }

  /** Everyone leaves at once (another room, or the room's end). */
  clear() {
    for (const figure of this.figures.values()) this.drop(figure);
    this.figures.clear();
    this.loads.clear();
    this.room++;
    this.stage = {};
  }

  /** Takes a person out of the room, with their own materials (the model's geometry is shared: it stays). */
  private drop(figure: Figure) {
    this.scene.remove(figure.model);
    for (const { material } of figure.materials) material.dispose();
    figure.model.traverse(node => { if (node instanceof T.Mesh && (node.material as T.Material).name === 'long-hair') node.geometry.dispose(); });
  }

  dispose() {
    this.gone = true;
    this.clear();
  }
}
