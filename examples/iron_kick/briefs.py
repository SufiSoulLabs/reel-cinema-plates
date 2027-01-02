"""Write look_briefs.json: the key pictures of Iron Kick. The same words for the man, his clothes, the place and the light go into every one."""
import json
from pathlib import Path

LIGHT = "Just after sunrise, on location, anamorphic lens: one low golden sun from the side rims hair, shoulders and cloth; everything it misses is cool and soft. Pale gold sky, thin high cloud. "
PLACE = "a wide beaten-earth pitch in a poor mountain village, old low timber houses with worn grey tiled roofs, green hills and blue mountains fading into haze"
FACE = "a real man of about thirty with a lean, sculptural face, high cheekbones, straight dark brows like two brush strokes, calm dark brown eyes, clean-shaven, sun-browned skin with pores and a light sheen of sweat, short black hair cropped close at the sides"
WEAR = "a loose washed-indigo cotton work shirt with a small flat collar, buttoned down the front, its short sleeves wide, wide cream cotton trousers to the ankle, a broad rust-red cotton sash wrapped round his waist with two long tails flying behind him, bare feet"
DUST = "Crumbs of dry earth and fine golden dust have jumped off the whole pitch and hang in the air. "
BALL = "an old round leather football with black and white panels, scuffed and dusty"
END = " Rich shadows, earth brown and indigo, rust red the one strong colour, real worn cloth with soft folds, fine film grain."
TURN = "turn the rough 3D blocking into a real film still. Keep the camera, framing, light, colours and the exact place, pose, outline and size of everything in image {n}. "
POSE = "refcontrol. Apply pose from image 1 with reference from image 2: " + TURN.format(n=2)
SAME = "Image {n} shows only the man and his clothes on plain grey: take his face and clothes from it and nothing else. "
GRAN = ("a tiny, sturdy grandmother of about eighty with a deeply lined brown face and soft white hair gathered at the back of her head. She wears a plum-coloured cotton blouse with sleeves to the elbow, a long faded grey cotton skirt, "
        "dark leggings and bare feet")

BRIEFS = {
    "f84": dict(refs=["sk84.png", "k84.png"], prompt=POSE + LIGHT + f"Seen from low down, a man hangs high in the air in a flying kick, open air between him and the ground far below. His right leg is thrust toward us, and {BALL}, large in front at the left, covers the foot that strikes it from behind. His other leg is folded beneath him, its bare foot hanging. "
                "One arm sweeps down and back at the left, the other is thrown out to the right for balance, each hand closed in a firm fist, four fingers curled in and the thumb folded across them; only his foot touches the ball. His face is calm, his eyes on the ball, lips closed. "
                f"He is {FACE}. He wears {WEAR}. {DUST}Behind him {PLACE}." + END),
    "f222": dict(refs=["k222.png"], prompt=TURN.format(n=1).capitalize() + LIGHT + f"{GRAN[0].upper() + GRAN[1:]}. She stands in the goal of a village pitch, both hands closed round the long straight wooden handle of her twig broom, one above the other, bent a little over her work, mild and unbothered, her eyes on the ground. "
                 f"The bristles of the broom have just stopped {BALL}, which rests against them on the ground. A low ridge of freshly ploughed dry earth runs from the front of the picture to the ball. Crumbs of dry earth and fine golden dust fly in the air. "
                 f"Above her is the plain wooden pole of the goal, with its post at the right. Behind her {PLACE}." + END),
    # the rest borrow the man from the best f84, cut out on grey (man.png), and the grandmother from the best f222 (gran.png)
    "f1": dict(refs=["sk1.png", "k1.png", "man.png"], prompt=POSE + SAME.format(n=3) + LIGHT + f"Seen from behind and to the side, a man runs across the empty pitch toward {BALL}, which drops toward him out of the sky, small and far off at the right. He is in the middle of a stride, head lifted, watching it. "
               f"He wears {WEAR}. The pitch is smooth and still, with his long soft shadow on it. Before him {PLACE}." + END),
    "f37": dict(refs=["sk37.png", "k37.png", "man.png"], prompt=POSE + SAME.format(n=3) + LIGHT + f"The instant of the strike, seen from the side: a man high in the air, his right leg stretched out straight and level to the right, the sole of his bare foot pressed flat into {BALL}, which is dented by the blow. His other leg is folded beneath him, its bare foot hanging. His near arm is drawn back at his side, the hand closed in a firm fist. "
                f"He is {FACE}. He wears {WEAR}. {DUST}Far below and behind him {PLACE}." + END),
    # no skeleton and no full figure here: with them the painter stepped back to show the whole man, once with a second head
    "f112": dict(refs=["k112.png", "face_ref.png"], prompt=TURN.format(n=1).capitalize() + "Image 2 is a close portrait of the same man: take his face, hair and shirt from it and nothing else. " + LIGHT + f"A close portrait: his head and shoulders fill the lower half of the picture against open sky, cut off at the chest by the bottom edge. His face is turned to the left as in the layout, his eyes on something at the left, lips closed, utterly calm. Sharp focus on the eyes, each iris clear, with a small point of sunlight in it. "
                 f"He is {FACE}. He wears a loose washed-indigo cotton work shirt with a small flat collar, buttoned down the front. A few specks of golden dust drift in the air. Far behind him, low and soft, {PLACE}." + END),
    "f168": dict(refs=["sk168.png", "k168.png", "man.png"], prompt=POSE + SAME.format(n=3) + LIGHT + f"Seen from behind and above his shoulder, a man hangs in the air in a flying kick, his back to us, his right leg stretched away from us, the sole of his foot on {BALL}. His near hand is closed in a firm fist beside his shoulder. Below him is the bare ground of the pitch. "
                 f"He wears {WEAR}. {DUST}Beyond him {PLACE}." + END),
    "f297": dict(refs=["k297.png", "gran.png"], prompt=TURN.format(n=1).capitalize() + "Image 2 shows only the grandmother and her broom on plain grey: take her face, clothes and broom from it and nothing else. " + LIGHT + f"{GRAN[0].upper() + GRAN[1:]}. She stands in the goal of a village pitch, both hands closed round the long straight wooden handle of her twig broom, one above the other, and looks at the ground before her, mild and unbothered. "
                 f"{BALL[0].upper() + BALL[1:]} lies at rest beside the bristles at the end of a low ridge of freshly ploughed dry earth. The dust has settled; the air is clear and still. Above her is the plain wooden pole of the goal. Behind her {PLACE}." + END),
}

if __name__ == "__main__":
    out = [{"name": k, "mask": f"film/mask_{int(k[1:]):04d}.png", "seed": 7, **v} for k, v in BRIEFS.items()]
    Path(__file__).with_name("look_briefs.json").write_text(json.dumps(out, indent=1) + "\n")
    print({b["name"]: len(b["prompt"].split()) for b in out})
