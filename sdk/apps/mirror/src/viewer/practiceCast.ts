// A finished practice leaves its last stage retained for results and replay.
// Restore the scene's opening cast only in the live viewer, including on reload.
export function practiceCast(scene: unknown, message: unknown) {
  const stage = message as { scene?: string; moment?: string; playing?: boolean; paused?: boolean };
  const file = scene as { name?: string; place?: {
    people?: { id: string; at: string; pose?: string }[];
    spots?: Record<string, number[]>;
  } };
  const place = file?.place;
  if (!stage?.moment || stage.playing !== false || stage.paused || !file?.name ||
      file.name !== stage.scene || !Array.isArray(place?.people) || !place.spots) return message;
  const spots = place.spots;
  const people = place.people.flatMap(person => {
    const at = spots[person.at];
    return person.at === 'away' || !Array.isArray(at) ? [] :
      [{ ...person, at, pose: person.pose ?? 'stand', speaking: false }];
  });
  return { ...stage, people };
}
