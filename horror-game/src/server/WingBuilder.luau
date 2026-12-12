-- MapLayout verisinden parçaları kurar: duvarlar, zemin/tavan, kapılar, lambalar, eşyalar, duvar düzenekleri.
-- Etkileşimli şeyleri (kapı, dolap, sigorta, anahtar, plan, büyük kapı) kurup döndürür; ne olacaklarına OpenMap karar verir.
-- Düzen koordinatı (x, y) dünyada origin * (x, yükseklik, -y) olur.
local CollectionService = game:GetService("CollectionService")

local Builder = require(script.Parent:WaitForChild("Builder"))
local Decor = require(script.Parent:WaitForChild("WingDecor"))
local MapLayout = require(script.Parent:WaitForChild("MapLayout"))

local C = MapLayout.Constants
local H = C.Height
local DOOR_W, DOOR_H = C.DoorWidth, C.DoorHeight

local WingBuilder = {}

export type Ctx = {
	origin: CFrame,
	rng: Random,
	count: number,
}

export type BuiltDoor = { door: MapLayout.Door, panel: BasePart, prompt: ProximityPrompt, cframe: CFrame }
export type BuiltPickup = { part: BasePart, prompt: ProximityPrompt, room: number }
export type BuiltLever = { part: BasePart, handle: BasePart, light: BasePart, prompt: ProximityPrompt, hinge: CFrame }
export type BuiltBoss = { room: MapLayout.Room, obstacles: { { x: number, y: number, r: number } }, levers: { BuiltLever } }
export type Built = {
	model: Model,
	doors: { BuiltDoor },
	containers: { BuiltPickup },
	hides: { BuiltPickup }, -- içine saklanılan dolaplar
	glass: { { x: number, y: number, r: number, part: BasePart } }, -- cam kırıkları (üstünden geçmek ses çıkarır)
	boss: BuiltBoss?, -- boss kanadında boss odası ve şalterler
	fuses: { BuiltPickup },
	plans: { BuiltPickup },
	key: BuiltPickup?, -- boss odasındaki ya da sigorta dolabındaki anahtar
	fuseBox: { part: BasePart, prompt: ProximityPrompt, light: BasePart, counter: TextLabel, cabinetDoor: BasePart, hinge: CFrame }?,
	gate: { left: BasePart, right: BasePart, prompt: ProximityPrompt, light: BasePart, cframe: CFrame }?,
	exit: { part: BasePart, prompt: ProximityPrompt }?,
}

type Rect = { x0: number, y0: number, x1: number, y1: number }

local function rgb(r: number, g: number, b: number): Color3
	return Color3.fromRGB(r, g, b)
end

---------------------------------------------------------------------------
-- Temel yardımcılar
---------------------------------------------------------------------------

local function at(ctx: Ctx, x: number, y: number, h: number): CFrame
	return ctx.origin * CFrame.new(x, h, -y)
end

-- Düzende (nx, ny) yönüne bakan CFrame
local function facing(ctx: Ctx, x: number, y: number, h: number, nx: number, ny: number): CFrame
	local pos = (ctx.origin * CFrame.new(x, h, -y)).Position
	local dir = ctx.origin:VectorToWorldSpace(Vector3.new(nx, 0, -ny))
	return CFrame.lookAt(pos, pos + dir)
end

local function adder(ctx: Ctx, parent: Instance): Decor.AddFn
	return function(size: Vector3, cframe: CFrame, color: Color3, material: Enum.Material?, name: string?): Part
		ctx.count += 1
		if ctx.count % 300 == 0 then
			task.wait() -- büyük kanatları kurarken oyunu dondurmamak için
		end
		return Builder.part({
			Name = name or "Part",
			Size = size,
			CFrame = cframe,
			Color = color,
			Material = material or Enum.Material.SmoothPlastic,
			Parent = parent,
		})
	end
end

local function prompt(part: BasePart, textKey: string, hold: number, distance: number?): ProximityPrompt
	local p = Instance.new("ProximityPrompt")
	p.Style = Enum.ProximityPromptStyle.Custom
	p.ActionText = textKey
	p.ObjectText = ""
	p.HoldDuration = hold
	p.MaxActivationDistance = distance or 8
	p.RequiresLineOfSight = false
	p:SetAttribute("TextKey", textKey)
	p.Parent = part
	return p
end

local function overlaps(a: Rect, b: Rect): boolean
	return a.x0 < b.x1 and a.x1 > b.x0 and a.y0 < b.y1 and a.y1 > b.y0
end

local function free(list: { Rect }, r: Rect): boolean
	for _, other in list do
		if overlaps(other, r) then
			return false
		end
	end
	return true
end

---------------------------------------------------------------------------
-- Duvar, zemin, lamba
---------------------------------------------------------------------------

local function buildWall(add: Decor.AddFn, ctx: Ctx, w: MapLayout.Wall, color: Color3, material: Enum.Material)
	local openings = table.clone(w.openings)
	table.sort(openings, function(p, q)
		return p.t < q.t
	end)
	local function piece(t0: number, t1: number, h0: number, h1: number)
		if t1 - t0 < 0.05 or h1 - h0 < 0.05 then
			return
		end
		local tm, hm = (t0 + t1) / 2, (h0 + h1) / 2
		if w.axis == "x" then
			add(Vector3.new(t1 - t0, h1 - h0, 1), at(ctx, tm, w.c, hm), color, material, "Wall")
		else
			add(Vector3.new(1, h1 - h0, t1 - t0), at(ctx, w.c, tm, hm), color, material, "Wall")
		end
	end
	local cursor = w.a
	for _, o in openings do
		piece(cursor, o.t - o.w / 2, 0, H)
		piece(o.t - o.w / 2, o.t + o.w / 2, o.h, H)
		cursor = o.t + o.w / 2
	end
	piece(cursor, w.b, 0, H)
end

local function buildSlab(add: Decor.AddFn, ctx: Ctx, r: Rect, theme: Decor.Theme)
	local w, d = r.x1 - r.x0, r.y1 - r.y0
	local cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
	add(Vector3.new(w, 1, d), at(ctx, cx, cy, -0.5), theme.corridorFloor, theme.corridorFloorMaterial, "Floor")
	local ceiling = add(Vector3.new(w, 1, d), at(ctx, cx, cy, H + 0.5), theme.ceiling, Enum.Material.Concrete, "Ceiling")
	ceiling.CastShadow = true
end

local function buildLamp(add: Decor.AddFn, ctx: Ctx, lamp: MapLayout.Lamp)
	local part = add(Vector3.new(4, 0.3, 1.5), at(ctx, lamp.x, lamp.y, H - 0.15), rgb(230, 236, 222), Enum.Material.Neon, "Lamp")
	part.CastShadow = false
	local light = Instance.new("PointLight")
	light.Range = if lamp.room then 20 else 24
	light.Brightness = 1.1
	light.Shadows = lamp.room
	light.Color = rgb(215, 235, 210)
	if lamp.mode == "off" then
		part.Material = Enum.Material.SmoothPlastic
		part.Color = rgb(55, 55, 55)
		return -- sönük lambaya ışık koyma (performans)
	elseif lamp.mode == "red" then
		light.Color = rgb(255, 40, 30)
		light.Brightness = 1.4
		part.Color = rgb(255, 60, 50)
	elseif lamp.mode == "flicker" then
		CollectionService:AddTag(light, "Flicker")
	end
	light.Parent = part
end

---------------------------------------------------------------------------
-- Kapılar
---------------------------------------------------------------------------

-- Kapının CFrame'i: duvarın ortasında, LookVector koridordan uzağa (odaya) bakar. Koridor yerel +Z tarafında.
local function buildDoor(add: Decor.AddFn, ctx: Ctx, door: MapLayout.Door, theme: Decor.Theme): BuiltDoor
	local nx, ny = door.nx, door.ny
	if door.fake then
		nx, ny = -nx, -ny
	end
	local cframe = facing(ctx, door.x, door.y, 0, nx, ny)
	local panel = add(Vector3.new(DOOR_W - 0.2, DOOR_H - 0.1, 0.4), cframe * CFrame.new(0, DOOR_H / 2, 0), theme.door, theme.doorMaterial, "Door")
	-- Kapı kolu ve tabela (iki yüzde)
	for _, side in { 1, -1 } do
		add(Vector3.new(0.5, 0.2, 0.3), cframe * CFrame.new(DOOR_W / 2 - 0.9, DOOR_H / 2 - 0.6, side * 0.32), rgb(170, 165, 150), Enum.Material.Metal, "Handle").Parent = panel
		local sign = add(Vector3.new(3, 1.1, 0.2), cframe * CFrame.new(0, DOOR_H + 1, side * 0.6), rgb(28, 28, 28), Enum.Material.SmoothPlastic, "DoorSign")
		Builder.label(sign, if side > 0 then Enum.NormalId.Back else Enum.NormalId.Front, door.label)
	end
	-- Kolu kapıyla birlikte hareket ettirmek için kaynakla
	for _, handle in panel:GetChildren() do
		if handle:IsA("BasePart") then
			handle.Anchored = false
			handle.CanCollide = false
			local weld = Instance.new("WeldConstraint")
			weld.Part0 = panel
			weld.Part1 = handle
			weld.Parent = handle
		end
	end
	return { door = door, panel = panel, prompt = prompt(panel, "OpenDoor", 0), cframe = cframe }
end

---------------------------------------------------------------------------
-- Oda dekoru
---------------------------------------------------------------------------

type Pickups = { containers: { BuiltPickup }, fuses: { BuiltPickup }, hides: { BuiltPickup } }

-- Kapıların önü boş kalsın: her kapının iki yanında 6 birim derinliğinde alan
local function doorZones(doors: { MapLayout.Door }): { Rect }
	local zones = {}
	for _, d in doors do
		local half = DOOR_W / 2 + 1
		if d.nx ~= 0 then
			table.insert(zones, { x0 = d.x - 6.5, y0 = d.y - half, x1 = d.x + 6.5, y1 = d.y + half })
		else
			table.insert(zones, { x0 = d.x - half, y0 = d.y - 6.5, x1 = d.x + half, y1 = d.y + 6.5 })
		end
	end
	return zones
end

-- Bir dikdörtgenin içinden, bir duvar yüzüne dayalı eşya yerleri.
type WallLine = { x: number, y: number, tx: number, ty: number, nx: number, ny: number, length: number }

local function innerWalls(r: Rect): { WallLine }
	local x0, y0, x1, y1 = r.x0 + 0.5, r.y0 + 0.5, r.x1 - 0.5, r.y1 - 0.5
	return {
		{ x = x0, y = y0, tx = 1, ty = 0, nx = 0, ny = 1, length = x1 - x0 }, -- alt duvar, içeri +y
		{ x = x1, y = y1, tx = -1, ty = 0, nx = 0, ny = -1, length = x1 - x0 }, -- üst
		{ x = x0, y = y1, tx = 0, ty = -1, nx = 1, ny = 0, length = y1 - y0 }, -- sol
		{ x = x1, y = y0, tx = 0, ty = 1, nx = -1, ny = 0, length = y1 - y0 }, -- sağ
	}
end

local function footprint(line: WallLine, t: number, w: number, d: number): Rect
	local ax, ay = line.x + line.tx * (t - w / 2), line.y + line.ty * (t - w / 2)
	local bx, by = line.x + line.tx * (t + w / 2) + line.nx * d, line.y + line.ty * (t + w / 2) + line.ny * d
	return { x0 = math.min(ax, bx), y0 = math.min(ay, by), x1 = math.max(ax, bx), y1 = math.max(ay, by) }
end

-- Duvar boyunca eşyaları dizer. Aranabilir dolapları ve saklanılan dolapları döndürür.
local function lineProps(add: Decor.AddFn, ctx: Ctx, line: WallLine, names: { string }, occupied: { Rect }, maxCount: number, gapMin: number, gapMax: number): ({ Part }, { Part })
	local rng = ctx.rng
	local containers = {}
	local hides = {}
	local t = 4.5 + rng:NextNumber(0, 3) -- köşeler boş kalır
	local placed = 0
	while placed < maxCount do
		local prop = Decor.Props[names[rng:NextInteger(1, #names)]]
		if t + prop.w > line.length - 4.5 then
			break
		end
		local center = t + prop.w / 2
		local rect = footprint(line, center, prop.w, prop.d)
		if free(occupied, rect) then
			table.insert(occupied, rect)
			local px, py = line.x + line.tx * center, line.y + line.ty * center
			local main = prop.build(add, facing(ctx, px, py, 0, line.nx, line.ny), rng)
			if prop.container and main then
				table.insert(containers, main)
			elseif prop.hide and main then
				table.insert(hides, main)
			end
			placed += 1
			t += prop.w + rng:NextNumber(gapMin, gapMax)
		else
			t += 1.5
		end
	end
	return containers, hides
end

-- Boss odasının duvarlarına 3 şalter (kapı önlerine ve sütunlara denk gelmeden)
local function buildLevers(add: Decor.AddFn, ctx: Ctx, r: Rect, occupied: { Rect }): { BuiltLever }
	local rng = ctx.rng
	local levers: { BuiltLever } = {}
	local lines = innerWalls(r)
	for i = #lines, 2, -1 do
		local j = rng:NextInteger(1, i)
		lines[i], lines[j] = lines[j], lines[i]
	end
	local function place(line: WallLine): boolean
		for _ = 1, 20 do
			local t = rng:NextNumber(5, line.length - 5)
			local rect = footprint(line, t, 3, 2)
			if free(occupied, rect) then
				table.insert(occupied, rect)
				local px, py = line.x + line.tx * t, line.y + line.ty * t
				local cf = facing(ctx, px, py, 0, line.nx, line.ny)
				local plate = add(Vector3.new(1.6, 2.6, 0.3), cf * CFrame.new(0, 4.2, -0.15), rgb(60, 60, 62), Enum.Material.DiamondPlate, "LeverPlate")
				add(Vector3.new(1.2, 0.5, 0.1), cf * CFrame.new(0, 5.15, -0.32), rgb(200, 170, 40), Enum.Material.SmoothPlastic, "LeverStripe")
				local hinge = cf * CFrame.new(0, 3.9, -0.5)
				local handle = add(Vector3.new(0.25, 1.5, 0.25), hinge * CFrame.Angles(math.rad(-20), 0, 0) * CFrame.new(0, 0.75, 0), rgb(150, 150, 155), Enum.Material.Metal, "LeverHandle")
				handle.CanCollide = false
				local knob = add(Vector3.new(0.5, 0.5, 0.5), handle.CFrame * CFrame.new(0, 0.8, 0), rgb(180, 30, 30), Enum.Material.SmoothPlastic, "LeverKnob")
				knob.Shape = Enum.PartType.Ball
				knob.CanCollide = false
				knob.Anchored = false
				local weld = Instance.new("WeldConstraint")
				weld.Part0 = handle
				weld.Part1 = knob
				weld.Parent = knob
				local light = add(Vector3.new(0.4, 0.4, 0.15), cf * CFrame.new(0, 6, -0.3), rgb(255, 40, 30), Enum.Material.Neon, "LeverLight")
				table.insert(levers, {
					part = plate,
					handle = handle,
					light = light,
					prompt = prompt(plate, "PullLever", 1.2, 7),
					hinge = hinge,
				})
				return true
			end
		end
		return false
	end
	-- Önce her şalter ayrı duvara, olmazsa herhangi bir duvara
	for _, line in lines do
		if #levers < 3 then
			place(line)
		end
	end
	local tries = 0
	while #levers < 3 and tries < 12 do
		tries += 1
		place(lines[rng:NextInteger(1, #lines)])
	end
	return levers
end

-- Anahtar parçası (boss'tan düşen anahtar da bununla yapılır)
function WingBuilder.makeKey(parent: Instance, cframe: CFrame): BuiltPickup
	local key = Builder.part({
		Name = "Key",
		Size = Vector3.new(0.3, 0.15, 1.4),
		CFrame = cframe,
		Color = rgb(212, 175, 55),
		Material = Enum.Material.Metal,
		Parent = parent,
	})
	key.CanCollide = false
	local glow = Instance.new("PointLight")
	glow.Color = rgb(255, 210, 90)
	glow.Range = 6
	glow.Brightness = 0.8
	glow.Parent = key
	return { part = key, prompt = prompt(key, "Take", 0.4), room = 0 }
end

local function decorateRoom(add: Decor.AddFn, ctx: Ctx, room: MapLayout.Room, theme: Decor.Theme, wing: MapLayout.Wing, out: Pickups, built: Built)
	local rng = ctx.rng
	local r: Rect = { x0 = room.x0, y0 = room.y0, x1 = room.x1, y1 = room.y1 }
	local cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
	local w, d = r.x1 - r.x0 - 1, r.y1 - r.y0 - 1

	-- Oda zemini (koridordan farklı renk)
	add(Vector3.new(w, 0.1, d), at(ctx, cx, cy, 0.05), theme.roomFloor, theme.roomFloorMaterial, "RoomFloor")

	local occupied = doorZones(room.doors)
	local containers: { Part } = {}

	if room.boss then
		-- Boss odası: sütunlar, ortada kürsü.
		local obstacles = {}
		for _, fx in { 0.25, 0.75 } do
			for _, fy in { 0.25, 0.75 } do
				local px, py = r.x0 + (r.x1 - r.x0) * fx, r.y0 + (r.y1 - r.y0) * fy
				local pillar: Rect = { x0 = px - 1.5, y0 = py - 1.5, x1 = px + 1.5, y1 = py + 1.5 }
				if free(occupied, pillar) then
					add(Vector3.new(3, H, 3), at(ctx, px, py, H / 2), rgb(80, 72, 70), Enum.Material.Concrete, "Pillar")
					table.insert(obstacles, { x = px, y = py, r = 2.1 })
					table.insert(occupied, pillar)
				end
			end
		end
		add(Vector3.new(4, 3.4, 4), at(ctx, cx, cy, 1.7), rgb(50, 45, 45), Enum.Material.Concrete, "Pedestal")
		table.insert(obstacles, { x = cx, y = cy, r = 2.8 })
		if wing.keyType == "boss" then
			-- Anahtar boss'un boynunda; odadaki 3 şalter indirilince boss sersemler ve anahtar düşer
			built.boss = { room = room, obstacles = obstacles, levers = buildLevers(add, ctx, r, occupied) }
		end
		return
	end

	-- Sigorta: yerde boş bir yerde (eşyalardan önce yeri ayrılır, hep bulunsun)
	if table.find(wing.fuseRooms, room.id) then
		local fx, fy = cx, cy
		for _ = 1, 40 do
			local tx = rng:NextNumber(r.x0 + 2.5, r.x1 - 2.5)
			local ty = rng:NextNumber(r.y0 + 2.5, r.y1 - 2.5)
			if free(occupied, { x0 = tx - 0.8, y0 = ty - 0.8, x1 = tx + 0.8, y1 = ty + 0.8 }) then
				fx, fy = tx, ty
				break
			end
		end
		table.insert(occupied, { x0 = fx - 1.5, y0 = fy - 1.5, x1 = fx + 1.5, y1 = fy + 1.5 })
		local fuse = add(Vector3.new(0.6, 1, 0.6), at(ctx, fx, fy, 0.6), rgb(230, 190, 60), Enum.Material.Neon, "Fuse")
		fuse.CanCollide = false
		add(Vector3.new(0.7, 0.2, 0.7), at(ctx, fx, fy, 0.2), rgb(40, 40, 40), Enum.Material.Metal, "FuseCap").Parent = fuse
		add(Vector3.new(0.7, 0.2, 0.7), at(ctx, fx, fy, 1.2), rgb(40, 40, 40), Enum.Material.Metal, "FuseCap").Parent = fuse
		table.insert(out.fuses, { part = fuse, prompt = prompt(fuse, "Take", 0), room = room.id })
	end

	-- Duvar boyunca eşyalar
	local lines = innerWalls(r)
	for _, line in lines do
		local found, hides = lineProps(add, ctx, line, theme.props, occupied, 3, 1, 4)
		for _, part in found do
			table.insert(containers, part)
		end
		for _, part in hides do
			table.insert(out.hides, { part = part, prompt = prompt(part, "Hide", 0, 6), room = room.id })
		end
	end

	-- Ortada bir eşya
	local centerName = theme.center[rng:NextInteger(1, #theme.center)]
	local center = Decor.Center[centerName]
	if center then
		local rect: Rect = { x0 = cx - center.w / 2, y0 = cy - center.d / 2, x1 = cx + center.w / 2, y1 = cy + center.d / 2 }
		if free(occupied, rect) and w >= 18 and d >= 18 then
			table.insert(occupied, rect)
			center.build(add, at(ctx, cx, cy, 0), rng)
		end
	end

	-- Anahtar odasında en az bir dolap olsun
	if room.id == wing.keyRoom and #containers == 0 then
		for _, line in lines do
			for _, part in (lineProps(add, ctx, line, { "fileCabinet", "nightstand" }, occupied, 1, 0, 0)) do
				table.insert(containers, part)
			end
			if #containers > 0 then
				break
			end
		end
		if #containers == 0 then
			table.insert(containers, add(Vector3.new(2, 2.4, 2), at(ctx, cx + 3, cy + 3, 1.2), rgb(150, 135, 110), Enum.Material.Wood, "Nightstand"))
		end
	end

	for _, part in containers do
		table.insert(out.containers, { part = part, prompt = prompt(part, "Search", 1, 7), room = room.id })
	end

	-- Bodrumda tavan boruları
	if theme.pipes then
		local pipe = add(Vector3.new(r.x1 - r.x0 - 1, 1.2, 1.2), at(ctx, cx, r.y0 + 2.5, H - 1.5), rgb(110, 85, 60), Enum.Material.CorrodedMetal, "Pipe")
		pipe.Shape = Enum.PartType.Cylinder
	end
end

-- Yerde cam kırıkları: üstünden geçen çok ses çıkarır (yaratıklar duyar)
local function buildGlass(add: Decor.AddFn, ctx: Ctx, x: number, y: number, built: Built)
	local rng = ctx.rng
	local first: Part? = nil
	for _ = 1, rng:NextInteger(8, 12) do
		local a = rng:NextNumber(0, math.pi * 2)
		local d = rng:NextNumber(0, 2.2)
		local shard = add(
			Vector3.new(rng:NextNumber(0.4, 1.1), 0.06, rng:NextNumber(0.3, 0.8)),
			at(ctx, x + math.cos(a) * d, y + math.sin(a) * d, 0.08) * CFrame.Angles(0, rng:NextNumber(0, math.pi), 0),
			rgb(185, 215, 225),
			Enum.Material.Glass,
			"Glass"
		)
		shard.Transparency = 0.25
		shard.Reflectance = 0.25
		shard.CanCollide = false
		shard.CastShadow = false
		first = first or shard
	end
	if first then
		table.insert(built.glass, { x = x, y = y, r = 2.8, part = first })
	end
end

-- Koridorlara birkaç eşya: duvar kenarında, kapıların ve düzeneklerin önünü kapatmadan
local function decorateCorridors(add: Decor.AddFn, ctx: Ctx, wing: MapLayout.Wing, theme: Decor.Theme, built: Built)
	local rng = ctx.rng
	local occupied = doorZones(wing.doors)
	for _, f in wing.fixtures do
		table.insert(occupied, { x0 = f.x - 6, y0 = f.y - 6, x1 = f.x + 6, y1 = f.y + 6 })
	end
	for _, c in wing.corridors do
		local long = math.max(c.x1 - c.x0, c.y1 - c.y0)
		if long > 20 and rng:NextNumber() < 0.6 then
			local lines = innerWalls(c)
			-- uzun kenarlardan biri
			local horizontal = (c.x1 - c.x0) > (c.y1 - c.y0)
			local line = if horizontal then lines[rng:NextInteger(1, 2)] else lines[rng:NextInteger(3, 4)]
			local _, hides = lineProps(add, ctx, line, theme.corridorProps, occupied, rng:NextInteger(1, 2), 6, 14)
			for _, part in hides do
				table.insert(built.hides, { part = part, prompt = prompt(part, "Hide", 0, 6), room = 0 })
			end
		end
	end
	-- Cam kırıkları: bazı uzun koridorların ortasında, kapı önlerine denk gelmeden
	local glassCount = 0
	for _, c in wing.corridors do
		local w, h = c.x1 - c.x0, c.y1 - c.y0
		if math.max(w, h) > 20 and glassCount < 4 and rng:NextNumber() < 0.3 then
			local gx = if w > h then rng:NextNumber(c.x0 + 5, c.x1 - 5) else (c.x0 + c.x1) / 2
			local gy = if w > h then (c.y0 + c.y1) / 2 else rng:NextNumber(c.y0 + 5, c.y1 - 5)
			local rect: Rect = { x0 = gx - 3, y0 = gy - 3, x1 = gx + 3, y1 = gy + 3 }
			if free(occupied, rect) then
				table.insert(occupied, rect)
				glassCount += 1
				buildGlass(add, ctx, gx, gy, built)
			end
		end
	end
end

---------------------------------------------------------------------------
-- Duvar düzenekleri: kat planı, sigorta kutusu ve kilitli dolap
---------------------------------------------------------------------------

local function buildFixture(add: Decor.AddFn, ctx: Ctx, f: MapLayout.Fixture, built: Built)
	-- f.x, f.y duvar ortasında; koridor yüzü 0.5 ileride. Yerel -Z koridora bakar.
	local base = facing(ctx, f.x, f.y, 0, f.nx, f.ny) * CFrame.new(0, 0, -0.5)
	if f.kind == "plan" then
		local board = add(Vector3.new(4.6, 3.4, 0.2), base * CFrame.new(0, 5.2, -0.1), rgb(30, 32, 30), Enum.Material.SmoothPlastic, "FloorPlan")
		add(Vector3.new(4.9, 3.7, 0.15), base * CFrame.new(0, 5.2, -0.02), rgb(120, 110, 90), Enum.Material.Wood, "PlanFrame")
		Builder.label(board, Enum.NormalId.Front, "KAT PLANI\nFLOOR PLAN", rgb(210, 200, 170))
		table.insert(built.plans, { part = board, prompt = prompt(board, "Inspect", 0, 7), room = 0 })
	elseif f.kind == "fusebox" then
		-- Solda sigorta kutusu, sağda kilitli dolap (anahtar içinde)
		local box = add(Vector3.new(2.2, 3, 0.8), base * CFrame.new(-2.4, 4.5, -0.4), rgb(110, 115, 105), Enum.Material.Metal, "FuseBox")
		local light = add(Vector3.new(0.4, 0.4, 0.2), base * CFrame.new(-2.4, 6.3, -0.15), rgb(200, 40, 30), Enum.Material.Neon, "FuseLight")
		local counter = Builder.label(add(Vector3.new(2, 0.6, 0.1), base * CFrame.new(-2.4, 3.6, -0.85), rgb(30, 30, 30)), Enum.NormalId.Front, "0 / 3", rgb(220, 200, 120))
		local cabinetCF = base * CFrame.new(2.2, 0, 0)
		add(Vector3.new(3.4, 6.4, 0.2), cabinetCF * CFrame.new(0, 3.2, -0.1), rgb(70, 74, 74), Enum.Material.Metal, "CabinetBack")
		for _, x in { -1.6, 1.6 } do
			add(Vector3.new(0.2, 6.4, 1.5), cabinetCF * CFrame.new(x, 3.2, -0.95), rgb(80, 84, 84), Enum.Material.Metal, "CabinetSide")
		end
		add(Vector3.new(3.4, 0.2, 1.5), cabinetCF * CFrame.new(0, 6.5, -0.95), rgb(80, 84, 84), Enum.Material.Metal, "CabinetTop")
		add(Vector3.new(3, 0.2, 1.4), cabinetCF * CFrame.new(0, 3, -0.9), rgb(80, 84, 84), Enum.Material.Metal, "CabinetShelf")
		local cabinetDoor = add(Vector3.new(3.2, 6.2, 0.15), cabinetCF * CFrame.new(0, 3.2, -1.65), rgb(95, 100, 100), Enum.Material.Metal, "CabinetDoor")
		Builder.label(cabinetDoor, Enum.NormalId.Front, "⚡", rgb(220, 190, 60))
		local key = add(Vector3.new(0.3, 0.15, 1.2), cabinetCF * CFrame.new(0, 3.2, -0.9), rgb(212, 175, 55), Enum.Material.Metal, "Key")
		key.CanCollide = false
		local keyPrompt = prompt(key, "Take", 0.4)
		keyPrompt.Enabled = false
		built.key = { part = key, prompt = keyPrompt, room = 0 }
		built.fuseBox = {
			part = box,
			prompt = prompt(box, "InsertFuse", 0.6),
			light = light,
			counter = counter,
			cabinetDoor = cabinetDoor,
			hinge = cabinetCF * CFrame.new(-1.6, 3.2, -1.65),
		}
	end
end

---------------------------------------------------------------------------
-- Kanadın çıkış kapısı (iki kanatlı metal kapı)
---------------------------------------------------------------------------

local function buildGate(add: Decor.AddFn, ctx: Ctx, wing: MapLayout.Wing, nextName: string, built: Built)
	local gw = C.PassageWidth - 1
	local cframe = facing(ctx, wing.gateX, wing.y1, 0, 0, 1) -- ileri (geçide) bakar
	local half = gw / 2
	local left = add(Vector3.new(half, C.GateHeight - 0.05, 0.6), cframe * CFrame.new(-half / 2, C.GateHeight / 2, 0), rgb(70, 72, 74), Enum.Material.DiamondPlate, "GateLeft")
	local right = add(Vector3.new(half, C.GateHeight - 0.05, 0.6), cframe * CFrame.new(half / 2, C.GateHeight / 2, 0), rgb(70, 72, 74), Enum.Material.DiamondPlate, "GateRight")
	for _, panel in { left, right } do
		local stripe = add(Vector3.new(half, 0.6, 0.65), panel.CFrame * CFrame.new(0, 1.5, 0), rgb(150, 40, 30), Enum.Material.SmoothPlastic, "Stripe")
		stripe.Anchored = false
		local weld = Instance.new("WeldConstraint")
		weld.Part0 = panel
		weld.Part1 = stripe
		weld.Parent = stripe
		stripe.Parent = panel
	end
	-- Kilit ışığı ve tabela (kanat tarafında, yerel +Z)
	local light = add(Vector3.new(1.2, 0.6, 0.3), cframe * CFrame.new(0, C.GateHeight + 0.6, 0.65), rgb(220, 40, 30), Enum.Material.Neon, "GateLight")
	local sign = add(Vector3.new(6, 1, 0.2), cframe * CFrame.new(0, C.GateHeight + 1.5, 0.62), rgb(25, 25, 25), Enum.Material.SmoothPlastic, "GateSign")
	Builder.label(sign, Enum.NormalId.Back, nextName, rgb(210, 200, 170))
	built.gate = { left = left, right = right, prompt = prompt(left, "OpenDoor", 0, 9), light = light, cframe = cframe }
end

---------------------------------------------------------------------------
-- Dışa açık işlevler
---------------------------------------------------------------------------

local function newBuilt(name: string): Built
	local model = Instance.new("Model")
	model.Name = name
	return {
		model = model,
		doors = {},
		containers = {},
		hides = {},
		glass = {},
		boss = nil,
		fuses = {},
		plans = {},
		key = nil,
		fuseBox = nil,
		gate = nil,
		exit = nil,
	}
end

-- Bir kanadı kurar. nextName: çıkış kapısının üstünde yazacak isim.
function WingBuilder.buildWing(ctx: Ctx, wing: MapLayout.Wing, nextName: string, entranceName: string): Built
	local theme = Decor.Themes[wing.theme]
	local built = newBuilt(`Wing{wing.index}`)
	local add = adder(ctx, built.model)

	for _, r in wing.floors do
		buildSlab(add, ctx, r, theme)
	end
	for _, w in wing.walls do
		buildWall(add, ctx, w, theme.wall, theme.wallMaterial)
	end
	for _, lamp in wing.lamps do
		buildLamp(add, ctx, lamp)
	end
	for _, door in wing.doors do
		table.insert(built.doors, buildDoor(add, ctx, door, theme))
	end
	local pickups: Pickups = { containers = built.containers, fuses = built.fuses, hides = built.hides }
	for _, room in wing.rooms do
		if not room.sealed then
			decorateRoom(add, ctx, room, theme, wing, pickups, built)
		end
	end
	decorateCorridors(add, ctx, wing, theme, built)
	for _, f in wing.fixtures do
		buildFixture(add, ctx, f, built)
	end
	buildGate(add, ctx, wing, nextName, built)

	-- Girişin üstünde kanadın adı (geçitten bakınca görünür)
	local sign = add(Vector3.new(8, 1.4, 0.2), facing(ctx, wing.entranceX, wing.y0, 0, 0, 1) * CFrame.new(0, C.GateHeight + 1, 0.62), rgb(25, 25, 25), Enum.Material.SmoothPlastic, "WingSign")
	Builder.label(sign, Enum.NormalId.Back, entranceName, rgb(210, 200, 170))
	return built
end

-- Başlangıç odası: arkada kapalı asansör kapıları.
function WingBuilder.buildStart(ctx: Ctx, area: MapLayout.Area): Built
	local theme = Decor.Themes.ward
	local built = newBuilt("Start")
	local add = adder(ctx, built.model)
	buildSlab(add, ctx, { x0 = area.x0 - 0.5, y0 = area.y0 - 0.5, x1 = area.x1 + 0.5, y1 = area.y1 - 0.5 }, theme)
	for _, w in area.walls do
		buildWall(add, ctx, w, rgb(150, 150, 140), Enum.Material.SmoothPlastic)
	end
	for _, lamp in area.lamps do
		buildLamp(add, ctx, lamp)
	end
	local back = facing(ctx, 0, area.y0, 0, 0, 1) * CFrame.new(0, 0, -0.5) -- arka duvarın iç yüzü, odaya bakar
	for _, x in { -1.6, 1.6 } do
		add(Vector3.new(3.1, 9, 0.3), back * CFrame.new(x, 4.5, -0.15), rgb(135, 138, 142), Enum.Material.Metal, "ElevatorDoor")
	end
	add(Vector3.new(7.6, 0.6, 0.4), back * CFrame.new(0, 9.3, -0.2), rgb(90, 90, 92), Enum.Material.Metal, "ElevatorFrame")
	local plate = add(Vector3.new(2.4, 1.6, 0.2), back * CFrame.new(0, 10.6, -0.1), rgb(25, 25, 25), Enum.Material.SmoothPlastic, "ElevatorPlate")
	Builder.label(plate, Enum.NormalId.Front, "13", rgb(200, 40, 30))
	add(Vector3.new(1.6, 1.6, 6), at(ctx, area.x0 + 1.4, area.y0 + 10, 0.8), rgb(70, 75, 80), Enum.Material.SmoothPlastic, "Bench")
	return built
end

-- Final odası: baş doktorun masası ve ÇIKIŞ kapısı.
function WingBuilder.buildFinale(ctx: Ctx, area: MapLayout.Area): Built
	local theme = Decor.Themes.office
	local built = newBuilt("Finale")
	local add = adder(ctx, built.model)
	buildSlab(add, ctx, { x0 = area.x0 - 0.5, y0 = area.y0 - 0.5, x1 = area.x1 + 0.5, y1 = area.y1 + 0.5 }, theme)
	for _, w in area.walls do
		buildWall(add, ctx, w, theme.wall, theme.wallMaterial)
	end
	for _, lamp in area.lamps do
		buildLamp(add, ctx, lamp)
	end
	local cx = (area.x0 + area.x1) / 2
	add(Vector3.new(9, 3.2, 4), at(ctx, cx, area.y1 - 9, 1.6), rgb(75, 50, 35), Enum.Material.Wood, "ChiefDesk")
	add(Vector3.new(3, 4, 3), at(ctx, cx, area.y1 - 12.5, 2), rgb(40, 30, 25), Enum.Material.Leather, "ChiefChair")
	for _, sx in { -1, 1 } do
		for i = 0, 2 do
			add(Vector3.new(2.5, 6, 3), at(ctx, cx + sx * (area.x1 - area.x0 - 4) / 2, area.y1 - 6 - i * 3.2, 3), rgb(85, 90, 95), Enum.Material.Metal, "FileCabinet")
		end
	end
	-- Arka duvarda yeşil ışıklı çıkış kapısı
	local exitCF = facing(ctx, cx, area.y1, 0, 0, -1) * CFrame.new(0, 0, -0.5)
	local exit = add(Vector3.new(6, 9, 0.3), exitCF * CFrame.new(0, 4.5, -0.15), rgb(60, 66, 62), Enum.Material.Metal, "ExitDoor")
	local exitSign = add(Vector3.new(4, 1.2, 0.2), exitCF * CFrame.new(0, 10, -0.1), rgb(30, 160, 70), Enum.Material.Neon, "ExitSign")
	Builder.label(exitSign, Enum.NormalId.Front, "ÇIKIŞ · EXIT", rgb(235, 255, 235))
	local glow = Instance.new("PointLight")
	glow.Color = rgb(60, 255, 120)
	glow.Range = 16
	glow.Brightness = 1.2
	glow.Parent = exitSign
	built.exit = { part = exit, prompt = prompt(exit, "Escape", 1.2, 8) }
	return built
end

-- Kat planı ekranı için kanadın özeti (istemciye gönderilir).
function WingBuilder.planData(wing: MapLayout.Wing, youX: number, youY: number)
	local corridors = {}
	for _, c in wing.corridors do
		table.insert(corridors, { c.x0, c.y0, c.x1, c.y1 })
	end
	local rooms = {}
	for _, room in wing.rooms do
		if not room.sealed then
			table.insert(rooms, { room.x0, room.y0, room.x1, room.y1, room.boss })
		end
	end
	return {
		letter = wing.letter,
		nameKey = Decor.Themes[wing.theme].nameKey,
		bounds = { wing.x0, wing.y0, wing.x1, wing.y1 },
		corridors = corridors,
		rooms = rooms,
		entrance = { wing.entranceX, wing.y0 },
		gate = { wing.gateX, wing.y1 },
		you = { youX, youY },
	}
end

return WingBuilder
