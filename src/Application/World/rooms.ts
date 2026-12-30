import { NEW_ROOM } from '../config';
import { ROOM_DATA as TODAY } from './roomData';
import { ROOM_DATA as BUILDERS } from './buildersRoomData';

/**
 * Which room this visit shows: today's, or the builder's room in preview (?room=new).
 * The rest of the scene takes the room's numbers and files from here.
 */
type RoomData = typeof TODAY & {
    // the photos on the string (click them from the desk view)
    polaroids?: { center: number[]; size: number[]; tilt: number }[];
    // furniture only this room has, for the football: [x0, x1, z0, z1] on the floor plan
    blocks?: number[][];
};

export const ROOM_DATA: RoomData = NEW_ROOM ? BUILDERS : TODAY;
export const ROOM_MODELS = NEW_ROOM ? 'models/BuildersRoom/' : 'models/Room/';
export const ROOM_WINDOWS = NEW_ROOM ? 'textures/builders-room/' : 'textures/room/';
