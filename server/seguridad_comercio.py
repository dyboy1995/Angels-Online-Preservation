"""Local Simplified Chinese character-packet compatibility fields."""
import os
import struct

CN_PROFILE = 'cn-8.6.5.7'
CN_CHARACTER_PACKET_SIZE = 0x1819
CN_PASSWORD_FLAG_OFFSET = 0x1761
CN_STAGE_OFFSET = 0x1773
CN_TRAVEL_MARK_OFFSET = 0x1763
CN_CHECKPOINT_STAGE_OFFSET = 0x1755
PASSWORD_CLEARED_MESSAGE = 906


def _travel_mark_fields(mark):
    if not isinstance(mark, dict):
        return 0, 0, 0
    try:
        stage = int(mark.get('stage') or 0) & 0xFFFFFFFF
        x = int(mark.get('x') or 0) & 0xFFFF
        y = int(mark.get('y') or 0) & 0xFFFF
    except (TypeError, ValueError):
        return 0, 0, 0
    return stage, x, y


def ajustar_ficha(packet, stage=None, travel_mark=None, checkpoint_stage=None):
    if os.environ.get('AO_CLIENT_PROTOCOL', 'igg') != CN_PROFILE:
        return packet
    if packet[:2] != b'\x02\x00':
        return packet
    result = bytearray(packet)
    if len(result) < CN_CHARACTER_PACKET_SIZE:
        result.extend(bytes(CN_CHARACTER_PACKET_SIZE - len(result)))
    result[CN_PASSWORD_FLAG_OFFSET] = 0
    if stage is not None:
        struct.pack_into('<I', result, CN_STAGE_OFFSET, int(stage) & 0xFFFFFFFF)
    # Angel Wings (1905) reads scene+0x6228, loaded from packet+0x1755.
    # This is independent of both the current map and the Mark Stone point.
    if checkpoint_stage is not None:
        struct.pack_into('<I', result, CN_CHECKPOINT_STAGE_OFFSET,
                         int(checkpoint_stage) & 0xFFFFFFFF)
    # The native item tooltip reads the saved mark from player fields
    # +0x1193c/+0x11940/+0x11944. Their only packet source is 0x0002.
    struct.pack_into('<IHH', result, CN_TRAVEL_MARK_OFFSET,
                     *_travel_mark_fields(travel_mark))
    return bytes(result)


def actualizar_checkpoint(session):
    """CN native Long14 updates the Wings tooltip without resetting item UI."""
    if os.environ.get('AO_CLIENT_PROTOCOL', 'igg') == CN_PROFILE:
        p = session.personaje
        # CN 005EEDA0 dispatches kind 14 to 006000B0 (table+0x44e8).
        # The handler copies the first value to the same scene+0x6228 field.
        session.enviar(struct.pack('<HIBBII', 0x001D, p.entity_id, 1, 14,
                                   p.checkpoint_stage, 0))


def procesar(session, opcode, body):
    if (opcode != 0x0049 or os.environ.get('AO_CLIENT_PROTOCOL', 'igg') != CN_PROFILE
            or session.rol != 'mundo' or not getattr(session, 'personaje', None)):
        return False
    if len(body) != 136:
        return True
    session.enviar(struct.pack('<HHB', 0x000D, PASSWORD_CLEARED_MESSAGE, 0) + bytes(3))
    return True
