"""Real proportions, and the drawing rules tested, from the US Army's body survey of 2012 (ANSUR II, public): 4,082 men and 1,986 women, measured by hand, one at a time.
python references/anatomy/measure.py FOLDER     prints every table of proportions.md and writes numbers.json, which check.py reads.
FOLDER holds ANSUR_II_MALE_Public.csv and ANSUR_II_FEMALE_Public.csv from https://tools.openlab.psu.edu/publicData/ . Plain Python, nothing to install.
Soldiers, 17 to 58, fit to serve: not everybody. Middle person first, then the tenth lowest and the tenth highest of a hundred."""
import csv, json, sys, pathlib, statistics as st
D = pathlib.Path(sys.argv[1]); num = lambda x: float(x) if x.replace('.', '', 1).isdigit() else 0.
P = [[{k.strip().lower(): num(v) for k, v in r.items() if k} for r in csv.DictReader(open(D / f'ANSUR_II_{w}_Public.csv', encoding='latin-1'))] for w in ('MALE', 'FEMALE')]
for book in P:
    for p in book:                                             # the survey has no "chin to top of head": eye to top (sitting) + chin to root of the nose. The root lies a little above the eye, so this is a few millimetres too much
        p['head'] = p['sittingheight'] - p['eyeheightsitting'] + p['mentonsellionlength']; p['elbow'] = p['acromialheight'] - p['acromionradialelength']; p['tips'] = p['wristheight'] - p['handlength']; p['finger'] = p['handlength'] - p['palmlength']; p['bmi'] = p['weightkg'] / 10 / (p['stature'] / 1000) ** 2
OUT = {'man': {}, 'woman': {}}
def q(v): c = st.quantiles(v, n=40); return [c[0], c[3], st.median(v), c[35], c[38]]
def row(name, f, unit=1, d=1, key=None, book=P):
    out = []
    for who, b in zip(('man', 'woman'), book):
        v = q([f(p) * unit for p in b]); out.append(f'{v[2]:.{d}f} ({v[1]:.{d}f} to {v[3]:.{d}f})')
        if key: OUT[who][key] = [round(x, 3) for x in v]
    print(f'| {name} | ' + ' | '.join(out) + ' |')
of = lambda a, b='stature': lambda p: p[a] / p[b]
def table(t, heads='men | women'): print(f'\n{t}\n\n| | {heads} |\n|---|---|---|')
print('people:', [len(b) for b in P]); table('HOW HIGH, hundredths of the height, from the ground')
for n, k, key in (('point of the shoulder', 'acromialheight', 'shoulder_y'), ('pit of the neck', 'suprasternaleheight', 'neck'), ('nipples (bust point)', 'chestheight', 'nipple'), ('elbow, arm hanging', 'elbow', 'elbow_y'), ('top of the hip bone', 'iliocristaleheight', None), ('navel', 'waistheightomphalion', 'navel'), ('hip, bony point on the outside', 'trochanterionheight', None), ('buttock, furthest back', 'buttockheight', None), ('wrist, arm hanging', 'wristheight', 'wrist_y'), ('crotch', 'crotchheight', 'crotch'), ('fingertips, arm hanging', 'tips', 'tips_y'), ('middle of the kneecap', 'kneeheightmidpatella', 'knee'), ('outer ankle bone', 'lateralmalleolusheight', 'ankle')): row(n, of(k), 100, key=key)
table('HOW LONG AND WIDE, hundredths of the height')
for n, k, key in (('head, chin to top (worked out)', 'head', 'head'), ('head, width without ears', 'headbreadth', 'head_w'), ('head, front to back', 'headlength', 'head_d'), ('arms spread, tip to tip', 'span', 'span'), ('upper arm', 'acromionradialelength', None), ('forearm', 'radialestylionlength', None), ('hand, wrist to tip', 'handlength', 'hand'), ('hand, width at the knuckles', 'handbreadth', 'hand_w'), ('foot, length', 'footlength', 'foot'), ('foot, width', 'footbreadthhorizontal', 'foot_w'), ('shoulders, bone to bone', 'biacromialbreadth', None), ('shoulders, outline', 'bideltoidbreadth', 'shoulders'), ('rib cage, width', 'chestbreadth', None), ('waist at the navel, width', 'waistbreadth', 'waist'), ('hips, width', 'hipbreadth', 'hips'), ('chest, depth', 'chestdepth', 'chest_d')): row(n, of(k), 100, key=key)
table('HOW THICK, all the way round, hundredths of the height')
for n, k in (('neck', 'neckcircumference'), ('chest', 'chestcircumference'), ('waist', 'waistcircumference'), ('hips', 'buttockcircumference'), ('upper arm, bent and tight', 'bicepscircumferenceflexed'), ('forearm, tight', 'forearmcircumferenceflexed'), ('wrist', 'wristcircumference'), ('thigh', 'thighcircumference'), ('above the knee', 'lowerthighcircumference'), ('calf', 'calfcircumference'), ('ankle', 'anklecircumference')): row(n, of(k), 100)
table('COMPARED WITH EACH OTHER')
row('heads high', of('stature', 'head'), 1, 2, 'heads'); row('shoulders (outline) in heads', of('bideltoidbreadth', 'head'), 1, 2, 'shoulders_heads'); row('hips in heads', of('hipbreadth', 'head'), 1, 2, 'hips_heads'); row('shoulders (outline) to hips', of('bideltoidbreadth', 'hipbreadth'), 1, 2, 'shoulders_hips'); row('waist to hips, seen from the front', of('waistbreadth', 'hipbreadth'), 1, 2, 'waist_hips'); row('hand to head', of('handlength', 'head'), 1, 2, 'hand_head'); row('foot to head', of('footlength', 'head'), 1, 2, 'foot_head'); row('foot to hand', of('footlength', 'handlength'), 1, 2); row('hand, width to length', of('handbreadth', 'handlength'), 1, 2, 'hand_shape'); row('middle finger to whole hand, palm side', of('finger', 'handlength'), 1, 2, 'finger_hand'); row('foot, width to length', of('footbreadthhorizontal', 'footlength'), 1, 2, 'foot_shape'); row('between the pupils to head width', lambda p: p['interpupillarybreadth'] / 10 / p['headbreadth'], 1, 2, 'eyes_head'); row('head width to head height', of('headbreadth', 'head'), 1, 2, 'head_shape'); row('cheekbones to head width', of('bizygomaticbreadth', 'headbreadth'), 1, 2)
table('IN CENTIMETRES')
row('height', lambda p: p['stature'], .1); row('weight, kg', lambda p: p['weightkg'], .1, 0); row('head, chin to top', lambda p: p['head'], .1); row('hand', lambda p: p['handlength'], .1); row('foot', lambda p: p['footlength'], .1); row('between the pupils', lambda p: p['interpupillarybreadth'], .01, 1); row('ear', lambda p: p['earlength'], .1)
table('RULES ARTISTS TEACH')
row('"arms spread = height": 1.00', of('span'), 1, 2); row('"the crotch is halfway": 50', of('crotchheight'), 100); row('"height = 6 1/3 feet": 6.33', of('stature', 'footlength'), 1, 2); row('"kneecap = 2 feet up": 2.00', of('kneeheightmidpatella', 'footlength'), 1, 2); row('"the foot is as long as the forearm": 1.00', of('footlength', 'radialestylionlength'), 1, 2); row('"height = ten hands": 10', of('stature', 'handlength'), 1, 2); row('"forearm = three quarters of the upper arm": 0.75', of('radialestylionlength', 'acromionradialelength'), 1, 2); row('"twice round the wrist = round the neck": 1.00', lambda p: 2 * p['wristcircumference'] / p['neckcircumference'], 1, 2); row('"twice round the neck = round the waist": 1.00', lambda p: 2 * p['neckcircumference'] / p['waistcircumference'], 1, 2)
def ends(b, k, n=10): s = sorted(b, key=lambda p: p[k]); m = len(s) // n; return [s[:m], s[-m:]]
for who, b in zip(('men', 'women'), P):
    table(f'TALL AND SHORT, {who}', 'shortest tenth | tallest tenth')
    for n, k in (('crotch', 'crotchheight'), ('head', 'head'), ('hand', 'handlength'), ('foot', 'footlength'), ('shoulders, bone to bone', 'biacromialbreadth')): row(n, of(k), 100, book=ends(b, 'stature'))
    row('heads high', of('stature', 'head'), 1, 2, book=ends(b, 'stature'))
    table(f'LEAN AND HEAVY, {who}', 'lightest tenth for their height | heaviest tenth')
    for n, k in (('head, width', 'headbreadth'), ('hand, length', 'handlength'), ('neck, round', 'neckcircumference'), ('chest, round', 'chestcircumference'), ('waist, round', 'waistcircumference'), ('hips, width', 'hipbreadth'), ('thigh, round', 'thighcircumference'), ('calf, round', 'calfcircumference'), ('ankle, round', 'anklecircumference'), ('wrist, round', 'wristcircumference'), ('shoulders, bone to bone', 'biacromialbreadth'), ('shoulders, outline', 'bideltoidbreadth')): row(n, of(k), 100, book=ends(b, 'bmi'))
(pathlib.Path(__file__).parent / 'numbers.json').write_text(json.dumps({'order': 'rare below, tenth lowest, middle, tenth highest, rare above (2.5, 10, 50, 90, 97.5 of a hundred)', **OUT}, indent=0))
