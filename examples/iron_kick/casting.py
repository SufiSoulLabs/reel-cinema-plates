"""Write cast_briefs.json: 24 different cooks in one light and one framing, so only the person differs. `python casting.py`, then scripts/look_frames.py --takes 2.

Change a person by changing his line. Say who he is, never that he is beautiful.
"""
import json
from pathlib import Path

CLOTHES = {
    "indigo": "He wears a wrap-front shirt of thin washed indigo cotton, open at the neck, with wide sleeves that catch the air, and a long cream linen apron tied high with a narrow rust-red sash.",
    "linen": "He wears a sleeveless undyed linen wrap shirt showing lean working arms, a deep indigo cloth thrown long over one shoulder, and a flour-dusted dark blue apron.",
    "rust": "He wears a loose faded rust-red cotton shirt with rolled sleeves over a white undershirt, and a long white apron whose loose ends lift in the wind.",
    "ink": "He wears a soft ink-black cotton shirt with a stand collar, faded grey at the seams, its sleeves pushed past the elbow, and a long white apron.",
    "moss": "He wears a moss-green quilted cotton vest over a cream shirt with full sleeves, and a long undyed canvas apron.",
    "white": "He wears a collarless white cotton shirt worn thin with washing, half untucked, sleeves rolled high, and a long charcoal apron with a red cord.",
}
WHO = [
    ("indigo", "of about twenty-eight with a lean, finely cut face, high cheekbones, straight dark brows, calm deep-set eyes and long black hair half tied back, loose strands moving in the wind"),
    ("linen", "of about forty with a handsome weathered face, strong nose, short grey-flecked beard, crow's feet and an amused half smile kept in his eyes, his black hair cropped short"),
    ("rust", "of about twenty-four with an open, boyish, striking face, full lips, thick brows, a small scar through one brow and tousled black hair falling over his forehead"),
    ("ink", "of about thirty-five with a long narrow face, hollow cheeks, a high bridged nose broken once, heavy-lidded eyes and a loose topknot with grey at the temples"),
    ("moss", "of about thirty-one with a broad square jaw, wide cheekbones, deep brown sun-dark skin, a flat strong nose and a shaved head with a day's stubble"),
    ("white", "of about fifty-five, silver hair swept straight back to the collar, a deeply lined noble face, white moustache and bright, mischievous black eyes"),
    ("indigo", "of about twenty-two, slight and long-necked, with a pointed chin, large watchful eyes, one ear standing out a little and a blunt uneven fringe he cut himself"),
    ("rust", "of about forty-five, heavy-shouldered and round-faced, with a thick neck, dimpled chin, warm creased eyes and curly black hair damp with steam"),
    ("linen", "of about twenty-nine with wind-burned red cheeks, a wide mouth, pale brown eyes, sun-bleached brown-black hair in a short thick braid and a turquoise stud in one ear"),
    ("ink", "of about thirty-eight with a hawk-like face, sharp black eyes set close, a narrow beard along the jaw and shoulder-length hair tied at the nape"),
    ("white", "of about twenty-six with a heart-shaped face, soft eyes that turn down at the corners, a beauty mark under the left one and glossy chin-length black hair tucked behind his ears"),
    ("moss", "of about sixty, thin and upright as a reed, with a long grey beard, high bald forehead, sunken cheeks and very clear, still eyes"),
    ("indigo", "of about thirty-three with dark copper skin, a strong curved nose, thick straight lashes, a full black moustache and a loose cloth headband holding back wavy hair"),
    ("rust", "of about twenty-seven, freckled across the nose, with narrow smiling eyes, a gap between his front teeth, dark auburn-black hair in a messy knot and flour on one cheek"),
    ("linen", "of about forty-eight with a boxer's face, a flattened nose, a split scar on the upper lip, grey stubble on the scalp and unexpectedly gentle eyes"),
    ("ink", "of about twenty-five with a severe, sculptural face, very high cheekbones, smooth clean-shaven cheeks, brows like two brush strokes and hair cropped close at the sides and long on top"),
    ("white", "of about thirty-six with a tired, tender face, shadowed eyes, a long straight nose, a week's beard and loose black waves cut to the jaw"),
    ("moss", "of about thirty with one brown eye and one grey, a wide forehead, sharp chin, light beard at the corners of the mouth and hair tied in a rough cloth"),
    ("indigo", "of about fifty with a bony, humorous face, enormous eyebrows, deep smile lines, large ears and a thin grey queue over one shoulder"),
    ("rust", "of about thirty-four, tall and rangy, with a long jaw, black stubble, deep dimples, a burn mark on the side of the neck and hair flattened by sweat"),
    ("linen", "of about twenty-three with a full round face, smooth dark skin, tightly curled black hair, a proud straight neck and a level, unblinking look"),
    ("ink", "of about forty-two with a scholar's face, fine lips, silver at the temples, thin round wire spectacles pushed up on his head and ink-dark tired eyes"),
    ("white", "of about thirty with a wolfish lean face, amber-brown eyes, a crooked grin held back at one corner and thick black hair standing up in the wind"),
    ("moss", "of about thirty-nine with a wide calm moon of a face, small steady eyes, a cleft chin, shaved temples and a heavy black braid to the waist"),
]
SCENE = ("A half-length portrait, chest to crown, at eye level on a long lens, the background far out of focus. Just after sunrise on a beaten-earth pitch in a mountain village: low golden sun from behind his right "
         "shoulder rims his hair and shoulder, and pale dust lit by it throws a soft warm light back onto his face, so both eyes are clear and each holds a small glint. Cool blue-green hills behind. Skin with pores, "
         "fine sweat, worn cloth, natural colours, fine film grain.")

if __name__ == "__main__":
    out = [{"name": f"cook_{i:02d}", "prompt": f"A film still. A noodle cook {who}. {CLOTHES[c]} {SCENE}", "seed": 7} for i, (c, who) in enumerate(WHO, 1)]
    Path(__file__).with_name("cast_briefs.json").write_text(json.dumps(out, indent=1) + "\n")
    print(len(out), "cooks, longest brief", max(len(b["prompt"].split()) for b in out), "words")
