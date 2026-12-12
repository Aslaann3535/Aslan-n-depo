-- Açık haritanın düzeni: sadece veri üretir, parça kurmaz (WingBuilder kurar).
-- Bu dosya hiçbir şey require etmez; böylece Roblox dışında da çalıştırılıp test edilebilir.
--
-- Koordinatlar: x sağa, y ileri (dünyada -Z). Duvarlar orta çizgileriyle tutulur, kalınlık 1.
-- Bir harita: başlangıç odası (asansör) -> 5 kanat -> final odası. Kanatlar arasında kısa geçitler var.
-- Her kanat: NX x NY kavşaklı bir koridor ağı. Kavşaklar arası koridorlar rastgele bir ağaç + birkaç döngü
-- (bazı koridorlar kapalı, çıkmaz sokaklar oluşur). Koridorların arasındaki bloklar 1-4 odaya bölünür.
-- Odalara koridordan kapı açılır; kalan duvarlara açılmayan sahte kapılar konur.
--
-- Köşe kuralı (z-fighting olmasın diye): x yönündeki duvarlar uçlarda 0.5 uzar ve köşeyi kapatır,
-- y yönündeki duvarlar köşeler arasına sığar. Kapalı koridor uçları ve ara duvarlar da buna uyar.
local MapLayout = {}

local CW = 16 -- koridor genişliği (duvar orta çizgileri arası)
local HEIGHT = 13
local DOOR_W = 6
local DOOR_H = 9
local GATE_W = 10
local GATE_H = 11
local PASSAGE = 16 -- kanatlar arası geçidin uzunluğu
local PASSAGE_W = 12 -- geçit genişliği (duvar orta çizgileri arası)
local NX, NY = 5, 4
local WINGS = 5
local START_W, START_D = 18, 20
local FINALE_W, FINALE_D = 30, 30
local SPACING = { 48, 56, 64 }
local THEMES = { "ward", "morgue", "lab", "basement", "office" }
local LETTERS = { "A", "B", "C", "D", "E" }

MapLayout.Constants = {
	Corridor = CW,
	Height = HEIGHT,
	DoorWidth = DOOR_W,
	DoorHeight = DOOR_H,
	GateWidth = GATE_W,
	GateHeight = GATE_H,
	Passage = PASSAGE,
	PassageWidth = PASSAGE_W,
	Wings = WINGS,
}

---------------------------------------------------------------------------
-- Rastgele sayı (her yerde aynı sonucu veren basit xorshift)
---------------------------------------------------------------------------

local Rng = {}
Rng.__index = Rng

export type Rng = typeof(setmetatable({} :: { state: number }, Rng))

function Rng.new(seed: number): Rng
	local s = bit32.band(math.floor(seed), 0xFFFFFFFF)
	if s == 0 then
		s = 0x9E3779B9
	end
	local self = setmetatable({ state = s }, Rng)
	for _ = 1, 8 do
		self:next()
	end
	return self
end

function Rng.next(self: Rng): number
	local x = self.state
	x = bit32.bxor(x, bit32.lshift(x, 13))
	x = bit32.bxor(x, bit32.rshift(x, 17))
	x = bit32.bxor(x, bit32.lshift(x, 5))
	self.state = x
	return x / 4294967296
end

function Rng.int(self: Rng, a: number, b: number): number
	return a + math.floor(self:next() * (b - a + 1))
end

function Rng.range(self: Rng, a: number, b: number): number
	return a + self:next() * (b - a)
end

function Rng.chance(self: Rng, p: number): boolean
	return self:next() < p
end

function Rng.pick<T>(self: Rng, list: { T }): T
	return list[self:int(1, #list)]
end

function Rng.shuffle<T>(self: Rng, list: { T })
	for i = #list, 2, -1 do
		local j = self:int(1, i)
		list[i], list[j] = list[j], list[i]
	end
end

MapLayout.Rng = Rng

---------------------------------------------------------------------------
-- Türler
---------------------------------------------------------------------------

export type Opening = { t: number, w: number, h: number }
export type Wall = { axis: string, c: number, a: number, b: number, openings: { Opening } }
export type Rect = { x0: number, y0: number, x1: number, y1: number }
export type Door = {
	id: number,
	x: number,
	y: number,
	nx: number, -- kapının açıldığı yön (oda içine; sahte kapıda koridora)
	ny: number,
	fake: boolean,
	label: string,
}
export type Fixture = { kind: string, x: number, y: number, nx: number, ny: number }
export type Lamp = { x: number, y: number, mode: string, room: boolean }
export type Room = {
	id: number,
	x0: number,
	y0: number,
	x1: number,
	y1: number,
	boss: boolean,
	sealed: boolean,
	dist: number,
	doors: { Door },
	links: { number }, -- iç kapıyla bağlı odalar
}
export type Wing = {
	index: number,
	letter: string,
	theme: string,
	keyType: string, -- "search" | "puzzle" | "boss"
	x0: number,
	y0: number,
	x1: number,
	y1: number,
	xs: { number },
	ys: { number },
	entranceX: number,
	gateX: number,
	spawn: { x: number, y: number },
	floors: { Rect }, -- kanat zemini ve sonraki geçidin zemini
	corridors: { Rect },
	rooms: { Room },
	walls: { Wall },
	doors: { Door },
	fixtures: { Fixture },
	lamps: { Lamp },
	bossRoom: number,
	keyRoom: number?, -- "search": anahtar bu odadaki bir dolapta
	fuseRooms: { number }, -- "puzzle": sigortalar bu odalarda
	nodes: { { x: number, y: number } }, -- koridor kavşakları (yaratıkların yol bulması için)
	edges: { { a: number, b: number } }, -- kavşakları bağlayan koridorlar
	entranceNode: number,
}
export type Area = { x0: number, y0: number, x1: number, y1: number, walls: { Wall }, lamps: { Lamp } }
export type Layout = {
	seed: number,
	start: Area,
	startSpawn: { x: number, y: number },
	wings: { Wing },
	finale: Area,
}

---------------------------------------------------------------------------
-- Yardımcılar
---------------------------------------------------------------------------

local function wall(axis: string, c: number, a: number, b: number): Wall
	return { axis = axis, c = c, a = a, b = b, openings = {} }
end

type Item = { t: number, w: number }

-- Aynı duvardaki kapılar/eşyalar arasında en az 2 birim boşluk kalır.
local function fits(items: { Item }, t: number, w: number): boolean
	for _, item in items do
		if math.abs(item.t - t) < (item.w + w) / 2 + 2 then
			return false
		end
	end
	return true
end

-- [t0, t1] aralığındaki bir duvar parçasında w genişliğinde boş yer arar.
local function findSpot(rng: Rng, items: { Item }, t0: number, t1: number, w: number): number?
	local lo, hi = t0 + 0.5 + w / 2 + 1, t1 - 0.5 - w / 2 - 1
	if hi < lo then
		return nil
	end
	for _ = 1, 12 do
		local t = math.floor(rng:range(lo, hi) * 2 + 0.5) / 2
		if fits(items, t, w) then
			return t
		end
	end
	return nil
end

local function lampMode(rng: Rng, on: number, flicker: number): string
	local roll = rng:next()
	if roll < on then
		return "on"
	elseif roll < on + flicker then
		return "flicker"
	end
	return "off"
end

---------------------------------------------------------------------------
-- Kanat
---------------------------------------------------------------------------

type Side = {
	axis: string,
	c: number,
	a: number, -- iç kısım: kapılar a..b arasında
	b: number,
	nx: number, -- koridora bakan yön
	ny: number,
	open: boolean, -- karşısında koridor var mı
	wall: Wall,
	items: { Item },
	nodeA: number,
	nodeB: number,
}

type RoomSide = { side: Side, t0: number, t1: number }

type BuildRoom = Room & { sides: { RoomSide } }

local function nodeId(i: number, j: number): number
	return i + (j - 1) * NX
end

local function buildWing(rng: Rng, index: number, entranceX: number, wingY0: number, keyType: string): Wing
	-- Kavşak koordinatları
	local xs, ys = {}, {}
	xs[1] = 0
	for i = 2, NX do
		xs[i] = xs[i - 1] + rng:pick(SPACING)
	end
	local entranceCol = rng:int(1, NX)
	local shift = entranceX - xs[entranceCol]
	for i = 1, NX do
		xs[i] += shift
	end
	ys[1] = wingY0 + CW / 2
	for j = 2, NY do
		ys[j] = ys[j - 1] + rng:pick(SPACING)
	end
	local X0, X1 = xs[1] - CW / 2, xs[NX] + CW / 2
	local Y0, Y1 = wingY0, ys[NY] + CW / 2
	local gateCol = rng:int(1, NX)
	local gateX = xs[gateCol]

	local wing: Wing = {
		index = index,
		letter = LETTERS[index],
		theme = THEMES[index],
		keyType = keyType,
		x0 = X0,
		y0 = Y0,
		x1 = X1,
		y1 = Y1,
		xs = xs,
		ys = ys,
		entranceX = entranceX,
		gateX = gateX,
		spawn = { x = entranceX, y = Y0 + 6 },
		floors = { { x0 = X0 - 0.5, y0 = Y0 - 0.5, x1 = X1 + 0.5, y1 = Y1 + 0.5 } },
		corridors = {},
		rooms = {},
		walls = {},
		doors = {},
		fixtures = {},
		lamps = {},
		bossRoom = 0,
		keyRoom = nil,
		fuseRooms = {},
		nodes = {},
		edges = {},
		entranceNode = nodeId(entranceCol, 1),
	}

	-- Koridorlar: rastgele ağaç (her kavşağa ulaşılır) + %30 ihtimalle ek koridorlar (döngüler)
	type Edge = { key: string, a: number, b: number }
	local allEdges: { Edge } = {}
	for j = 1, NY do
		for i = 1, NX - 1 do
			table.insert(allEdges, { key = `h{i},{j}`, a = nodeId(i, j), b = nodeId(i + 1, j) })
		end
	end
	for j = 1, NY - 1 do
		for i = 1, NX do
			table.insert(allEdges, { key = `v{i},{j}`, a = nodeId(i, j), b = nodeId(i, j + 1) })
		end
	end
	rng:shuffle(allEdges)
	local parent = {}
	for id = 1, NX * NY do
		parent[id] = id
	end
	local function root(id: number): number
		while parent[id] ~= id do
			parent[id] = parent[parent[id]]
			id = parent[id]
		end
		return id
	end
	local edges: { [string]: boolean } = {}
	for _, edge in allEdges do
		local ra, rb = root(edge.a), root(edge.b)
		if ra ~= rb then
			parent[ra] = rb
			edges[edge.key] = true
		elseif rng:chance(0.3) then
			edges[edge.key] = true
		end
	end
	local function hasH(i: number, j: number): boolean
		return edges[`h{i},{j}`] == true
	end
	local function hasV(i: number, j: number): boolean
		return edges[`v{i},{j}`] == true
	end

	-- Kavşaklar arası en kısa yollar (girişten uzaklık; anahtarı uzağa koymak için)
	local nodeX, nodeY = {}, {}
	for j = 1, NY do
		for i = 1, NX do
			nodeX[nodeId(i, j)] = xs[i]
			nodeY[nodeId(i, j)] = ys[j]
			wing.nodes[nodeId(i, j)] = { x = xs[i], y = ys[j] }
		end
	end
	for _, edge in allEdges do
		if edges[edge.key] then
			table.insert(wing.edges, { a = edge.a, b = edge.b })
		end
	end
	local dist: { number } = {}
	for id = 1, NX * NY do
		dist[id] = math.huge
	end
	dist[nodeId(entranceCol, 1)] = 0
	local done = {}
	for _ = 1, NX * NY do
		local best, bestD = 0, math.huge
		for id = 1, NX * NY do
			if not done[id] and dist[id] < bestD then
				best, bestD = id, dist[id]
			end
		end
		if best == 0 then
			break
		end
		done[best] = true
		for _, edge in allEdges do
			if edges[edge.key] and (edge.a == best or edge.b == best) then
				local other = if edge.a == best then edge.b else edge.a
				local d = bestD + math.abs(nodeX[other] - nodeX[best]) + math.abs(nodeY[other] - nodeY[best])
				if d < dist[other] then
					dist[other] = d
				end
			end
		end
	end

	-- Koridor dikdörtgenleri (kat planı ve lambalar için)
	for j = 1, NY do
		for i = 1, NX do
			table.insert(wing.corridors, { x0 = xs[i] - CW / 2, y0 = ys[j] - CW / 2, x1 = xs[i] + CW / 2, y1 = ys[j] + CW / 2 })
			local mode = lampMode(rng, 0.3, 0.15)
			table.insert(wing.lamps, { x = xs[i], y = ys[j], mode = mode, room = false })
		end
	end
	for j = 1, NY do
		for i = 1, NX - 1 do
			if hasH(i, j) then
				table.insert(wing.corridors, { x0 = xs[i] + CW / 2, y0 = ys[j] - CW / 2, x1 = xs[i + 1] - CW / 2, y1 = ys[j] + CW / 2 })
				if rng:chance(0.35) then
					table.insert(wing.lamps, { x = (xs[i] + xs[i + 1]) / 2, y = ys[j], mode = lampMode(rng, 0.4, 0.25), room = false })
				end
			end
		end
	end
	for j = 1, NY - 1 do
		for i = 1, NX do
			if hasV(i, j) then
				table.insert(wing.corridors, { x0 = xs[i] - CW / 2, y0 = ys[j] + CW / 2, x1 = xs[i] + CW / 2, y1 = ys[j + 1] - CW / 2 })
				if rng:chance(0.35) then
					table.insert(wing.lamps, { x = xs[i], y = (ys[j] + ys[j + 1]) / 2, mode = lampMode(rng, 0.4, 0.25), room = false })
				end
			end
		end
	end

	-- Dış duvarlar
	local bottom = wall("x", Y0, X0 - 0.5, X1 + 0.5)
	table.insert(bottom.openings, { t = entranceX, w = PASSAGE_W - 1, h = GATE_H })
	local top = wall("x", Y1, X0 - 0.5, X1 + 0.5)
	table.insert(top.openings, { t = gateX, w = PASSAGE_W - 1, h = GATE_H })
	local left = wall("y", X0, Y0 + 0.5, Y1 - 0.5)
	local right = wall("y", X1, Y0 + 0.5, Y1 - 0.5)
	for _, w in { bottom, top, left, right } do
		table.insert(wing.walls, w)
	end

	-- Sonraki kanada geçit: iki yan duvar ve zemin (kapı, kanadın üst duvarında)
	local nextY0 = Y1 + PASSAGE
	table.insert(wing.walls, wall("y", gateX - PASSAGE_W / 2, Y1 + 0.5, nextY0 - 0.5))
	table.insert(wing.walls, wall("y", gateX + PASSAGE_W / 2, Y1 + 0.5, nextY0 - 0.5))
	table.insert(wing.floors, { x0 = gateX - PASSAGE_W / 2 - 0.5, y0 = Y1 + 0.5, x1 = gateX + PASSAGE_W / 2 + 0.5, y1 = nextY0 - 0.5 })
	table.insert(wing.lamps, { x = gateX, y = Y1 + PASSAGE / 2, mode = "red", room = false })

	-- Kapalı koridorların uçlarına duvar (bazen sahte kapıyla)
	type EndWall = { w: Wall, nx: number, ny: number }
	local endWalls: { EndWall } = {}
	for j = 1, NY do
		for i = 1, NX - 1 do
			if not hasH(i, j) then
				local a, b = ys[j] - CW / 2 + 0.5, ys[j] + CW / 2 - 0.5
				table.insert(endWalls, { w = wall("y", xs[i] + CW / 2, a, b), nx = -1, ny = 0 })
				table.insert(endWalls, { w = wall("y", xs[i + 1] - CW / 2, a, b), nx = 1, ny = 0 })
			end
		end
	end
	for j = 1, NY - 1 do
		for i = 1, NX do
			if not hasV(i, j) then
				local a, b = xs[i] - CW / 2 + 0.5, xs[i] + CW / 2 - 0.5
				table.insert(endWalls, { w = wall("x", ys[j] + CW / 2, a, b), nx = 0, ny = -1 })
				table.insert(endWalls, { w = wall("x", ys[j + 1] - CW / 2, a, b), nx = 0, ny = 1 })
			end
		end
	end

	-- Bloklar ve odalar
	local rooms: { BuildRoom } = {}
	local sides: { Side } = {}
	type Block = { i: number, j: number, x0: number, y0: number, x1: number, y1: number, sides: { [string]: Side }, rooms: { BuildRoom }, dist: number }
	local blocks: { Block } = {}
	for j = 1, NY - 1 do
		for i = 1, NX - 1 do
			local bx0, bx1 = xs[i] + CW / 2, xs[i + 1] - CW / 2
			local by0, by1 = ys[j] + CW / 2, ys[j + 1] - CW / 2
			local block: Block = { i = i, j = j, x0 = bx0, y0 = by0, x1 = bx1, y1 = by1, sides = {}, rooms = {}, dist = math.huge }
			local function addSide(name: string, axis: string, c: number, a: number, b: number, nx: number, ny: number, open: boolean, na: number, nb: number)
				local w = if axis == "x" then wall("x", c, a - 0.5, b + 0.5) else wall("y", c, a + 0.5, b - 0.5)
				table.insert(wing.walls, w)
				local side: Side = { axis = axis, c = c, a = a, b = b, nx = nx, ny = ny, open = open, wall = w, items = {}, nodeA = na, nodeB = nb }
				block.sides[name] = side
				table.insert(sides, side)
			end
			addSide("bottom", "x", by0, bx0, bx1, 0, -1, hasH(i, j), nodeId(i, j), nodeId(i + 1, j))
			addSide("top", "x", by1, bx0, bx1, 0, 1, hasH(i, j + 1), nodeId(i, j + 1), nodeId(i + 1, j + 1))
			addSide("left", "y", bx0, by0, by1, -1, 0, hasV(i, j), nodeId(i, j), nodeId(i, j + 1))
			addSide("right", "y", bx1, by0, by1, 1, 0, hasV(i + 1, j), nodeId(i + 1, j), nodeId(i + 1, j + 1))
			for _, name in { "bottom", "top", "left", "right" } do
				local side = block.sides[name]
				if side.open then
					block.dist = math.min(block.dist, dist[side.nodeA], dist[side.nodeB])
				end
			end
			table.insert(blocks, block)
		end
	end

	-- Boss bloğu: girişten uzak, en az bir koridora bakan bloklardan biri
	local candidates = {}
	for _, block in blocks do
		if block.dist < math.huge then
			table.insert(candidates, block)
		end
	end
	table.sort(candidates, function(a, b)
		return a.dist > b.dist
	end)
	local bossBlock = candidates[rng:int(1, math.min(3, #candidates))]

	local nextRoomId = 0
	local function newRoom(block: Block, x0: number, y0: number, x1: number, y1: number): BuildRoom
		nextRoomId += 1
		local room: BuildRoom = {
			id = nextRoomId,
			x0 = x0,
			y0 = y0,
			x1 = x1,
			y1 = y1,
			boss = false,
			sealed = false,
			dist = math.huge,
			doors = {},
			links = {},
			sides = {},
		}
		-- Odanın blok kenarına denk gelen kenarları
		local s = block.sides
		if math.abs(y0 - block.y0) < 0.01 then
			table.insert(room.sides, { side = s.bottom, t0 = x0, t1 = x1 })
		end
		if math.abs(y1 - block.y1) < 0.01 then
			table.insert(room.sides, { side = s.top, t0 = x0, t1 = x1 })
		end
		if math.abs(x0 - block.x0) < 0.01 then
			table.insert(room.sides, { side = s.left, t0 = y0, t1 = y1 })
		end
		if math.abs(x1 - block.x1) < 0.01 then
			table.insert(room.sides, { side = s.right, t0 = y0, t1 = y1 })
		end
		table.insert(rooms, room)
		table.insert(block.rooms, room)
		return room
	end

	local function addDoor(fake: boolean, x: number, y: number, nx: number, ny: number): Door
		local door: Door = { id = #wing.doors + 1, x = x, y = y, nx = nx, ny = ny, fake = fake, label = "" }
		table.insert(wing.doors, door)
		return door
	end

	-- İç kapı: bölme duvarında iki oda arasında
	type Partition = { w: Wall, items: { Item } }
	local function link(partition: Partition, roomA: BuildRoom, roomB: BuildRoom, t0: number, t1: number, axis: string, c: number)
		local t = findSpot(rng, partition.items, t0, t1, DOOR_W)
		if not t then
			return
		end
		table.insert(partition.items, { t = t, w = DOOR_W })
		table.insert(partition.w.openings, { t = t, w = DOOR_W, h = DOOR_H })
		local x, y = if axis == "x" then t else c, if axis == "x" then c else t
		local nx, ny = if axis == "x" then 0 else 1, if axis == "x" then 1 else 0
		local door = addDoor(false, x, y, nx, ny)
		table.insert(roomA.doors, door)
		table.insert(roomB.doors, door)
		table.insert(roomA.links, roomB.id)
		table.insert(roomB.links, roomA.id)
	end

	for _, block in blocks do
		local w, h = block.x1 - block.x0, block.y1 - block.y0
		local split = "whole"
		if block == bossBlock then
			split = "whole"
		elseif w >= 32 and h >= 32 then
			split = rng:pick({ "whole", "sx", "sx", "sy", "sy", "quad", "quad", "quad" })
		elseif w >= 32 then
			split = rng:pick({ "whole", "sx", "sx", "sx" })
		elseif h >= 32 then
			split = rng:pick({ "whole", "sy", "sy", "sy" })
		end
		local sx = math.floor(rng:range(block.x0 + 15, block.x1 - 15) + 0.5)
		local sy = math.floor(rng:range(block.y0 + 15, block.y1 - 15) + 0.5)
		local chanceLink = 0.35

		if split == "whole" then
			local room = newRoom(block, block.x0, block.y0, block.x1, block.y1)
			room.boss = block == bossBlock
		elseif split == "sx" then
			local a = newRoom(block, block.x0, block.y0, sx, block.y1)
			local b = newRoom(block, sx, block.y0, block.x1, block.y1)
			local p: Partition = { w = wall("y", sx, block.y0 + 0.25, block.y1 - 0.25), items = {} }
			table.insert(wing.walls, p.w)
			if rng:chance(chanceLink) then
				link(p, a, b, block.y0, block.y1, "y", sx)
			end
		elseif split == "sy" then
			local a = newRoom(block, block.x0, block.y0, block.x1, sy)
			local b = newRoom(block, block.x0, sy, block.x1, block.y1)
			local p: Partition = { w = wall("x", sy, block.x0 + 0.25, block.x1 - 0.25), items = {} }
			table.insert(wing.walls, p.w)
			if rng:chance(chanceLink) then
				link(p, a, b, block.x0, block.x1, "x", sy)
			end
		else
			local bl = newRoom(block, block.x0, block.y0, sx, sy)
			local br = newRoom(block, sx, block.y0, block.x1, sy)
			local tl = newRoom(block, block.x0, sy, sx, block.y1)
			local tr = newRoom(block, sx, sy, block.x1, block.y1)
			local px: Partition = { w = wall("x", sy, block.x0 + 0.25, block.x1 - 0.25), items = {} }
			local pyLow: Partition = { w = wall("y", sx, block.y0 + 0.25, sy - 0.25), items = {} }
			local pyHigh: Partition = { w = wall("y", sx, sy + 0.25, block.y1 - 0.25), items = {} }
			for _, p in { px, pyLow, pyHigh } do
				table.insert(wing.walls, p.w)
			end
			if rng:chance(chanceLink) then
				link(px, bl, tl, block.x0, sx, "x", sy)
			end
			if rng:chance(chanceLink) then
				link(px, br, tr, sx, block.x1, "x", sy)
			end
			if rng:chance(chanceLink) then
				link(pyLow, bl, br, block.y0, sy, "y", sx)
			end
			if rng:chance(chanceLink) then
				link(pyHigh, tl, tr, sy, block.y1, "y", sx)
			end
		end
	end

	-- Koridordan oda kapıları: koridora bakan her odaya bir kapı, büyüklere bazen iki
	local function sidePoint(side: Side, t: number): (number, number)
		if side.axis == "x" then
			return t, side.c
		end
		return side.c, t
	end
	local function placeDoor(room: BuildRoom, rs: RoomSide, fake: boolean): Door?
		local side = rs.side
		local t = findSpot(rng, side.items, rs.t0, rs.t1, DOOR_W)
		if not t then
			return nil
		end
		table.insert(side.items, { t = t, w = DOOR_W })
		table.insert(side.wall.openings, { t = t, w = DOOR_W, h = DOOR_H })
		local x, y = sidePoint(side, t)
		local door = if fake then addDoor(true, x, y, side.nx, side.ny) else addDoor(false, x, y, -side.nx, -side.ny)
		table.insert(room.doors, door)
		if not fake then
			-- Girişten uzaklık: kapının bulunduğu koridorun iki ucundan kısa olanı
			local da = dist[side.nodeA] + math.abs(nodeX[side.nodeA] - x) + math.abs(nodeY[side.nodeA] - y)
			local db = dist[side.nodeB] + math.abs(nodeX[side.nodeB] - x) + math.abs(nodeY[side.nodeB] - y)
			room.dist = math.min(room.dist, da, db)
		end
		return door
	end

	for _, room in rooms do
		local open = {}
		for _, rs in room.sides do
			if rs.side.open then
				table.insert(open, rs)
			end
		end
		rng:shuffle(open)
		local wanted = if #open == 0 then 0 elseif room.boss or (#open >= 2 and rng:chance(0.2)) then math.min(2, #open) else 1
		for k = 1, wanted do
			placeDoor(room, open[k], false)
		end
	end

	-- İç kapılardan ulaşılan odalar
	for _ = 1, 4 do
		for _, room in rooms do
			for _, otherId in room.links do
				local other = rooms[otherId]
				if other.dist + 8 < room.dist then
					room.dist = other.dist + 8
				end
			end
		end
	end
	for _, room in rooms do
		room.sealed = room.dist == math.huge
	end

	-- Duvar eşyaları: 2 kat planı, bulmacalı kanatta sigorta kutusu + kilitli dolap
	local openSides = {}
	for _, side in sides do
		if side.open then
			table.insert(openSides, side)
		end
	end
	local function addFixture(kind: string, width: number)
		for _ = 1, 30 do
			local side = rng:pick(openSides)
			local t = findSpot(rng, side.items, side.a, side.b, width)
			if t then
				table.insert(side.items, { t = t, w = width })
				local x, y = sidePoint(side, t)
				table.insert(wing.fixtures, { kind = kind, x = x, y = y, nx = side.nx, ny = side.ny })
				return
			end
		end
	end
	addFixture("plan", 5)
	addFixture("plan", 5)
	if keyType == "puzzle" then
		addFixture("fusebox", 9)
	end

	-- Sahte kapılar: koridora bakan her duvarda yaklaşık 13 birimde bir kapı olacak kadar
	for _, side in openSides do
		local target = math.floor((side.b - side.a) / 13)
		for _ = 1, target * 3 do
			if #side.items >= target then
				break
			end
			local t = findSpot(rng, side.items, side.a, side.b, DOOR_W)
			if t then
				-- Kapının arkasındaki oda (dekor bu kapıyı da hesaba katsın)
				for _, room in rooms do
					for _, rs in room.sides do
						if rs.side == side and t > rs.t0 + DOOR_W / 2 + 1 and t < rs.t1 - DOOR_W / 2 - 1 then
							table.insert(side.items, { t = t, w = DOOR_W })
							table.insert(side.wall.openings, { t = t, w = DOOR_W, h = DOOR_H })
							local x, y = sidePoint(side, t)
							table.insert(room.doors, addDoor(true, x, y, side.nx, side.ny))
						end
					end
				end
			end
		end
	end
	-- Dış duvarlarda ve kapalı koridor uçlarında da sahte kapılar
	local perimeter: { { w: Wall, nx: number, ny: number, t0: number, t1: number } } = {}
	for i = 1, NX - 1 do
		if hasH(i, 1) then
			table.insert(perimeter, { w = bottom, nx = 0, ny = 1, t0 = xs[i] + CW / 2, t1 = xs[i + 1] - CW / 2 })
		end
		if hasH(i, NY) then
			table.insert(perimeter, { w = top, nx = 0, ny = -1, t0 = xs[i] + CW / 2, t1 = xs[i + 1] - CW / 2 })
		end
	end
	for j = 1, NY - 1 do
		if hasV(1, j) then
			table.insert(perimeter, { w = left, nx = 1, ny = 0, t0 = ys[j] + CW / 2, t1 = ys[j + 1] - CW / 2 })
		end
		if hasV(NX, j) then
			table.insert(perimeter, { w = right, nx = -1, ny = 0, t0 = ys[j] + CW / 2, t1 = ys[j + 1] - CW / 2 })
		end
	end
	for _, p in perimeter do
		if rng:chance(0.55) then
			local t = math.floor(rng:range(p.t0 + 6, p.t1 - 6) * 2 + 0.5) / 2
			table.insert(p.w.openings, { t = t, w = DOOR_W, h = DOOR_H })
			local x, y = if p.w.axis == "x" then t else p.w.c, if p.w.axis == "x" then p.w.c else t
			addDoor(true, x, y, p.nx, p.ny)
		end
	end
	for _, e in endWalls do
		table.insert(wing.walls, e.w)
		if rng:chance(0.45) then
			local t = (e.w.a + e.w.b) / 2
			table.insert(e.w.openings, { t = t, w = DOOR_W, h = DOOR_H })
			local x, y = if e.w.axis == "x" then t else e.w.c, if e.w.axis == "x" then e.w.c else t
			addDoor(true, x, y, e.nx, e.ny)
		end
	end

	-- Kapı numaraları: karışık sırayla, sahte kapılar gerçeklerden ayırt edilmesin
	local order = {}
	for k = 1, #wing.doors do
		order[k] = k
	end
	rng:shuffle(order)
	for n, k in order do
		wing.doors[k].label = string.format("%s-%02d", wing.letter, n)
	end

	-- Oda lambaları ve boss odası
	for _, room in rooms do
		if not room.sealed then
			local cx, cy = (room.x0 + room.x1) / 2, (room.y0 + room.y1) / 2
			if room.boss then
				table.insert(wing.lamps, { x = cx, y = cy - (room.y1 - room.y0) / 4, mode = "red", room = true })
				table.insert(wing.lamps, { x = cx, y = cy + (room.y1 - room.y0) / 4, mode = "red", room = true })
			else
				table.insert(wing.lamps, { x = cx, y = cy, mode = lampMode(rng, 0.35, 0.15), room = true })
			end
		end
	end

	-- Anahtar ve sigorta odaları: girişten uzak, açık odalar
	local reachable = {}
	for _, room in rooms do
		if not room.sealed and not room.boss then
			table.insert(reachable, room)
		end
		if room.boss then
			wing.bossRoom = room.id
		end
	end
	table.sort(reachable, function(a, b)
		return a.dist > b.dist
	end)
	if keyType == "search" and #reachable > 0 then
		wing.keyRoom = reachable[rng:int(1, math.max(1, math.floor(#reachable * 0.4)))].id
	elseif keyType == "puzzle" then
		local pool = {}
		for k = 1, math.max(3, math.floor(#reachable * 0.75)) do
			if reachable[k] then
				table.insert(pool, reachable[k].id)
			end
		end
		rng:shuffle(pool)
		for k = 1, math.min(3, #pool) do
			table.insert(wing.fuseRooms, pool[k])
		end
	end

	for _, room in rooms do
		table.insert(wing.rooms, {
			id = room.id,
			x0 = room.x0,
			y0 = room.y0,
			x1 = room.x1,
			y1 = room.y1,
			boss = room.boss,
			sealed = room.sealed,
			dist = room.dist,
			doors = room.doors,
			links = room.links,
		})
	end
	return wing
end

---------------------------------------------------------------------------
-- Bütün harita
---------------------------------------------------------------------------

function MapLayout.generate(seed: number): Layout
	local rng = Rng.new(seed)

	-- Anahtar türleri: ilk 4 kanatta üç tür de en az bir kez; son kanatta boss (baş doktor).
	local keyTypes = { "search", "puzzle", "boss", rng:pick({ "search", "puzzle" }) }
	rng:shuffle(keyTypes)
	table.insert(keyTypes, "boss")

	-- Başlangıç odası: y = 0..START_D, x = -START_W/2..START_W/2. Üst duvarı 1. kanadın dış duvarıdır.
	local start: Area = {
		x0 = -START_W / 2,
		y0 = 0,
		x1 = START_W / 2,
		y1 = START_D,
		walls = {
			wall("x", 0, -START_W / 2 - 0.5, START_W / 2 + 0.5),
			wall("y", -START_W / 2, 0.5, START_D - 0.5),
			wall("y", START_W / 2, 0.5, START_D - 0.5),
		},
		lamps = { { x = 0, y = START_D / 2, mode = "on", room = true } },
	}

	local wings: { Wing } = {}
	local entranceX, wingY0 = 0, START_D
	for index = 1, WINGS do
		local wing = buildWing(rng, index, entranceX, wingY0, keyTypes[index])
		table.insert(wings, wing)
		entranceX = wing.gateX
		wingY0 = wing.y1 + PASSAGE
	end

	-- Final odası: son kanadın geçidinin ucunda
	local fx0, fx1 = entranceX - FINALE_W / 2, entranceX + FINALE_W / 2
	local fy0, fy1 = wingY0, wingY0 + FINALE_D
	local finaleBottom = wall("x", fy0, fx0 - 0.5, fx1 + 0.5)
	table.insert(finaleBottom.openings, { t = entranceX, w = PASSAGE_W - 1, h = GATE_H })
	local finale: Area = {
		x0 = fx0,
		y0 = fy0,
		x1 = fx1,
		y1 = fy1,
		walls = {
			finaleBottom,
			wall("x", fy1, fx0 - 0.5, fx1 + 0.5),
			wall("y", fx0, fy0 + 0.5, fy1 - 0.5),
			wall("y", fx1, fy0 + 0.5, fy1 - 0.5),
		},
		lamps = { { x = entranceX, y = fy0 + FINALE_D / 2, mode = "on", room = true } },
	}

	return {
		seed = seed,
		start = start,
		startSpawn = { x = 0, y = 7 },
		wings = wings,
		finale = finale,
	}
end

-- Bir noktanın hangi kanatta olduğu (geçit, bir önceki kanada sayılır). Başlangıç odası = 1.
function MapLayout.wingAt(layout: Layout, y: number): number
	local found = 1
	for _, wing in layout.wings do
		if y >= wing.y0 then
			found = wing.index
		end
	end
	return found
end

return MapLayout
