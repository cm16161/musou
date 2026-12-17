extends SceneTree
## Headless checks of the GDScript simulation:
##   godot --headless --path godot --script res://tests/test_sim.gd

const DT := 1.0 / 60.0

var failures := 0


func _init() -> void:
	test_boon_draw()
	test_run_map()
	test_weaknesses_and_nemeses()
	test_mission_bot()
	test_full_run_bot()
	print('FAILED: %d' % failures if failures else 'ALL PASSED')
	quit(1 if failures else 0)


func check(ok: bool, what: String) -> void:
	if ok:
		print('  ok   ', what)
	else:
		failures += 1
		print('  FAIL ', what)


func test_boon_draw() -> void:
	print('boon draw')
	var rng := Rng.new(1)
	var offer := Defs.draw_boons(rng, {}, {})
	check(offer.size() == 3, 'three boons offered at the start')
	check(offer.all(func(b): return b.requires.is_empty()), 'nothing that needs a status is offered first')
	var held := {'light': Defs.BOONS[0], 'finisher': Defs.BOONS[7]}   # burn lights, chill finishers
	var with_duo := Defs.draw_boons(rng, held, {})
	check(with_duo[0].requires.size() > 1, 'a duo leads the offer once one is available')
	var narrowed := Defs.draw_boons(rng, {}, {}, 'poison')
	check(narrowed.all(func(b): return b.status == 'poison' or 'poison' in b.requires), 'status narrows the offer')


func test_weaknesses_and_nemeses() -> void:
	print('weaknesses and nemeses')
	var rng := Rng.new(1)
	var traits := Defs.counter_traits({'Sword': 10, 'Axe': 100, 'Bow': 50}, 2, rng)
	check(traits == ['nimble', 'shielded'], 'nemeses counter the most-used weapons (%s)' % [traits])

	var m := Game.Mission.new()
	m.nemeses = [Defs.Nemesis.new('Brask', 1, 'North Gate')]
	var g := Game.new(1, m)
	g.usage = {'Spear': 200}
	var pos: Vector2i = g.rooms.keys().filter(func(k): return g.rooms[k].nemesis != null)[0]
	g.enter_room(pos)
	var boss := g.commander()
	check(boss.nemesis == m.nemeses[0] and boss.traits == ['parrying'], 'a nemesis returns drilled against the Spear')
	check(m.nemeses[0].title() == 'Brask the Parrier', 'it takes its title from its trait')

	g.player.invulnerable = 1e9
	boss.fleeing = g.doors()[0]
	boss.speed = Defs.FLEE_SPEED
	var t := 0.0
	while boss.alive and t < 20.0:
		g.update(DT)
		t += DT
	check(not boss.alive and g.escaped == m.nemeses and m.nemeses[0].rank == 2,
			'a fleeing nemesis escapes and ranks up (rank %d)' % m.nemeses[0].rank)
	check(g.commander() == null, 'with its Commander gone the chamber stops reinforcing')


func test_run_map() -> void:
	print('run map')
	for s in 20:
		var run := Run.new(s)
		var floors: Array = run.floors
		var ok: bool = floors.size() == Run.FLOORS and floors[-1].size() == 1 and floors[-1][0].kind == Run.BOSS
		var reachable := {}
		for n in floors[0]:
			reachable[n] = true
		for f in floors.size() - 1:
			for n in floors[f]:
				ok = ok and n.children.size() > 0 and reachable.has(n)
				for c in n.children:
					reachable[c] = true
		ok = ok and reachable.has(floors[-1][0]) and floors[2].any(func(n): return n.kind == Run.REST)
		if not ok:
			check(false, 'map %d is connected, has a rest on floor 3 and ends at the boss' % s)
			return
	check(true, '20 maps connected, each with a rest on floor 3 and a boss at the top')


## Walks towards the nearest foe, aiming at it, and keeps attacking.
func bot_step(g: Game) -> void:
	var p := g.player
	var target: Game.Enemy = null
	var best := INF
	for e in g.alive_enemies():
		var d: float = e.pos.distance_to(p.pos)
		if d < best:
			best = d
			target = e
	if target == null:
		var side: String = g.doors().filter(func(s): return not g.neighbour(s).claimed).front() \
				if g.doors().any(func(s): return not g.neighbour(s).claimed) else g.doors().front()
		var to: Vector2 = g.door_point(side, -2.0) - p.pos
		g.set_move(to.sign())
		return
	var to := target.pos - p.pos
	g.set_aim(Vector2i(roundi(to.normalized().x), roundi(to.normalized().y)))
	g.set_move(to.sign() if best > 4 else Vector2.ZERO)
	if p.meter >= 100:
		g.request_attack('musou')
	elif p.combo_stage >= 3:
		g.request_attack('heavy')
	else:
		g.request_attack('light')


func play(g: Game, seconds: float) -> void:
	var t := 0.0
	while t < seconds and g.state in ['playing', 'boon']:
		if g.state == 'boon':
			g.choose_boon(0)
		bot_step(g)
		g.update(DT)
		t += DT


func test_mission_bot() -> void:
	print('single mission')
	var m := Game.Mission.new()
	m.cols = 2
	m.rows = 1
	m.garrison = 8
	m.boons = true
	var g := Game.new(7, m)
	check(g.state == 'boon' and g.offer.size() == 3, 'a boon mission opens with a choice of three')
	play(g, 240.0)
	check(g.stats.hits > 0 and g.stats.defeated > 0, 'the bot lands hits and defeats enemies (%d)' % g.stats.defeated)
	check(g.state == 'victory', 'the bot claims a 2x1 fortress of 8 (state %s)' % g.state)


func test_full_run_bot() -> void:
	print('full run')
	var run := Run.new(3, Vector2i(2, 1), 6)
	var missions := 0
	while run.state() in ['map', 'reward', 'mission'] and missions < 20:
		match run.state():
			'map':
				run.choose(0)
			'reward':
				run.pick(0)
			'mission':
				var g := run.start()
				play(g, 300.0)
				run.finish(g)
				missions += 1
	check(run.state() in ['won', 'lost'], 'a run on 2x1 boards ends (%s after %d missions)' % [run.state(), missions])
