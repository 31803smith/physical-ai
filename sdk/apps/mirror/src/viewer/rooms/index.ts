import { HOME, ROOMS, type Room as BuiltIn } from '../../rooms/index';

export { HOME };
export type { RoomBuild } from '../../rooms/index';
export const NIGHT = 'home-office-night';
export type Room = BuiltIn & { folder?: boolean; loose?: ReadonlySet<string>; club?: boolean; comedy?: boolean; onError?: (error: unknown) => void };

// Only titles and lazy builders enter the bundle. The simulator serves art for
// the selected environment. A folder takes precedence over a gallery preset.
const physics = import.meta.glob<{ loose: { id: string }[] }>('../../../../../../environments/*/physics.json', { eager: true, import: 'default' });
const manifests = import.meta.glob<{ title: string; music?: string; comedy?: boolean }>('../../../../../../environments/*/environment.json', { eager: true, import: 'default' });
type Builder = Awaited<ReturnType<NonNullable<Room['load']>>>;
const builders = new Map(Object.entries(import.meta.glob<Builder>('../../../../../../environments/*/room/*.ts')));
const rooms = new Map<string, Room>(ROOMS.map(room => [room.id, room]));
rooms.set(NIGHT, { id: NIGHT, label: 'Home office · Night', picture: import.meta.env.MODE === 'embedded' ? '/mirror/rooms/home-office-night.jpg' : 'morning.jpg', order: 1 });
for (const [path, { title: label, music, comedy }] of Object.entries(manifests)) {
  const folder = path.slice(0, path.lastIndexOf('/'));
  const id = folder.split('/').pop()!;
  const load = builders.get(folder + '/room/' + id + '.ts');
  if (load) {
    const world = physics[folder + '/physics.json'];
    rooms.set(id, { id, label, load, comedy, club: id === 'dj-club' || music === 'club',
      loose: world ? new Set(world.loose.map(body => body.id)) : undefined, order: rooms.size, folder: true,
      picture: '/mirror/rooms/' + id + '.jpg' });
  }
}

export const roomOf = (id?: string | null) => id ? rooms.get(id) : undefined;

/** A host can provide a lazy scene while keeping its assets outside Mirror. */
export function registerEnvironment(room: Room) {
  rooms.set(room.id, room);
}
