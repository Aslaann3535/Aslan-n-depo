-- Yaratıkların yol bulması. Kanadın koridor kavşakları, gerçek kapılar ve oda girişlerinden bir ağ kurar.
-- Ağdaki her çizgi duvara değmeden yürünebilir: koridor çizgileri koridorun ortasından geçer,
-- oda içindeki noktalar kapı önlerindedir (dekorda kapı önleri hep boş bırakılır).
-- Boss odaları ağa girmez (orası boss'un yeri). Hepsi düzen koordinatında (x sağ, y ileri).
local MapLayout = require(script.Parent:WaitForChild("MapLayout"))

local CW = MapLayout.Constants.Corridor
local ZONE = 4.5 -- kapının oda içindeki noktası, kapıdan bu kadar içeride
local OUTSIDE = 1.2 -- kapının koridordaki noktası

export type Link = { to: number, cost: number, door: number? }
export type Node = { x: number, y: number, links: { Link } }
export type Waypoint = { x: number, y: number, door: number? }
type Seg = { a: number, b: number, x0: number, y0: number, x1: number, y1: number, members: { number } }

local Nav = {}
Nav.__index = Nav

export type Nav = typeof(setmetatable(
	{} :: {
		wing: MapLayout.Wing,
		nodes: { Node },
		junctions: number,
		segs: { Seg },
		roomNodes: { [number]: { number } },
		blocked: { [number]: boolean }, -- ağa girmeyen odalar
	},
	Nav
))

local function dist(ax: number, ay: number, bx: number, by: number): number
	return math.sqrt((ax - bx) ^ 2 + (ay - by) ^ 2)
end

local function inRect(r: { x0: number, y0: number, x1: number, y1: number }, x: number, y: number, pad: number): boolean
	return x > r.x0 - pad and x < r.x1 + pad and y > r.y0 - pad and y < r.y1 + pad
end

function Nav.build(wing: MapLayout.Wing): Nav
	local self = setmetatable({
		wing = wing,
		nodes = {},
		junctions = #wing.nodes,
		segs = {},
		roomNodes = {},
		blocked = {},
	}, Nav)

	local function add(x: number, y: number): number
		table.insert(self.nodes, { x = x, y = y, links = {} })
		return #self.nodes
	end
	local function link(a: number, b: number, door: number?)
		local na, nb = self.nodes[a], self.nodes[b]
		local cost = dist(na.x, na.y, nb.x, nb.y)
		table.insert(na.links, { to = b, cost = cost, door = door })
		table.insert(nb.links, { to = a, cost = cost, door = door })
	end

	for _, n in wing.nodes do
		add(n.x, n.y)
	end
	for _, e in wing.edges do
		local a, b = wing.nodes[e.a], wing.nodes[e.b]
		table.insert(self.segs, {
			a = e.a,
			b = e.b,
			x0 = math.min(a.x, b.x) - CW / 2,
			y0 = math.min(a.y, b.y) - CW / 2,
			x1 = math.max(a.x, b.x) + CW / 2,
			y1 = math.max(a.y, b.y) + CW / 2,
			members = { e.a, e.b },
		})
		link(e.a, e.b)
	end

	-- Hangi gerçek kapı hangi odalara açılıyor
	local rooms: { [number]: MapLayout.Room } = {}
	local doorRooms: { [number]: { MapLayout.Room } } = {}
	local doors: { [number]: MapLayout.Door } = {}
	for _, room in wing.rooms do
		rooms[room.id] = room
		if room.boss or room.sealed then
			self.blocked[room.id] = true
		else
			self.roomNodes[room.id] = {}
		end
		for _, d in room.doors do
			if not d.fake then
				doors[d.id] = d
				doorRooms[d.id] = doorRooms[d.id] or {}
				table.insert(doorRooms[d.id], room)
			end
		end
	end

	local ids = {}
	for id in doors do
		table.insert(ids, id)
	end
	table.sort(ids)
	for _, id in ids do
		local d = doors[id]
		local list = doorRooms[id]
		if #list == 1 then
			-- Koridordan odaya kapı: n odanın içine bakar
			local room = list[1]
			if not self.blocked[room.id] then
				local p = add(d.x - d.nx * CW / 2, d.y - d.ny * CW / 2)
				local o = add(d.x - d.nx * OUTSIDE, d.y - d.ny * OUTSIDE)
				local z = add(d.x + d.nx * ZONE, d.y + d.ny * ZONE)
				link(p, o)
				link(o, z, d.id)
				table.insert(self.roomNodes[room.id], z)
				local pn = self.nodes[p]
				local found = false
				for _, seg in self.segs do
					if inRect(seg, pn.x, pn.y, 0.01) then
						local a, b = self.nodes[seg.a], self.nodes[seg.b]
						local onLine = (math.abs(a.x - b.x) < 0.01 and math.abs(pn.x - a.x) < 0.01)
							or (math.abs(a.y - b.y) < 0.01 and math.abs(pn.y - a.y) < 0.01)
						if onLine then
							link(p, seg.a)
							link(p, seg.b)
							table.insert(seg.members, p)
							found = true
							break
						end
					end
				end
				if not found then
					link(p, self:nearestJunction(pn.x, pn.y))
				end
			end
		elseif #list == 2 then
			-- İki oda arasındaki iç kapı
			local a, b = list[1], list[2]
			if not self.blocked[a.id] and not self.blocked[b.id] then
				local sa = if inRect(a, d.x + d.nx, d.y + d.ny, 0) then 1 else -1
				local za = add(d.x + d.nx * ZONE * sa, d.y + d.ny * ZONE * sa)
				local zb = add(d.x - d.nx * ZONE * sa, d.y - d.ny * ZONE * sa)
				link(za, zb, d.id)
				table.insert(self.roomNodes[a.id], za)
				table.insert(self.roomNodes[b.id], zb)
			end
		end
	end

	-- Aynı odadaki kapı önleri birbirine bağlı
	for _, list in self.roomNodes do
		for i = 1, #list do
			for j = i + 1, #list do
				link(list[i], list[j])
			end
		end
	end
	return self
end

function Nav.nearestJunction(self: Nav, x: number, y: number): number
	local best, bestD = 1, math.huge
	for id = 1, self.junctions do
		local n = self.nodes[id]
		local d = dist(n.x, n.y, x, y)
		if d < bestD then
			best, bestD = id, d
		end
	end
	return best
end

-- Noktadan düz çizgiyle gidilebilen ağ noktaları ve bulunduğu bölge.
-- Bölge: "r<oda>" ya da "s<koridor>" anahtarları. Ulaşılamayan odada boş liste döner.
-- Oda ve koridor dikdörtgenleri duvar ortasında birleşir: nokta duvarın hangi yanındaysa oraya sayılır.
function Nav.locate(self: Nav, x: number, y: number): ({ number }, { [string]: boolean })
	for _, room in self.wing.rooms do
		if inRect(room, x, y, 0) then
			local list = self.roomNodes[room.id]
			if list then
				return list, { [`r{room.id}`] = true }
			end
			return {}, {}
		end
	end
	local result, regions = {}, {}
	for i, seg in self.segs do
		if inRect(seg, x, y, 0) then
			regions[`s{i}`] = true
			for _, m in seg.members do
				table.insert(result, m)
			end
		end
	end
	if #result > 0 then
		return result, regions
	end
	return { self:nearestJunction(x, y) }, {}
end

-- (x0, y0) noktasından (x1, y1) noktasına yol. Ulaşılamıyorsa nil.
-- Dönen noktaların door alanı: o noktaya giderken geçilen kapı.
function Nav.path(self: Nav, x0: number, y0: number, x1: number, y1: number): ({ Waypoint }?, number)
	local startNodes, startRegions = self:locate(x0, y0)
	local goalNodes, goalRegions = self:locate(x1, y1)
	for key in startRegions do
		if goalRegions[key] then
			return { { x = x1, y = y1 } }, dist(x0, y0, x1, y1)
		end
	end
	if #startNodes == 0 or #goalNodes == 0 then
		return nil, math.huge
	end

	local n = #self.nodes
	local d, prev, prevDoor, done = {}, {}, {}, {}
	for i = 1, n do
		d[i] = math.huge
	end
	for _, s in startNodes do
		local node = self.nodes[s]
		d[s] = math.min(d[s], dist(x0, y0, node.x, node.y))
		prev[s] = 0
	end
	local goalSet = {}
	for _, g in goalNodes do
		goalSet[g] = true
	end
	local bestGoal, bestTotal = 0, math.huge
	while true do
		local u, ud = 0, math.huge
		for i = 1, n do
			if not done[i] and d[i] < ud then
				u, ud = i, d[i]
			end
		end
		if u == 0 or ud >= bestTotal then
			break
		end
		done[u] = true
		local node = self.nodes[u]
		if goalSet[u] then
			local total = ud + dist(node.x, node.y, x1, y1)
			if total < bestTotal then
				bestGoal, bestTotal = u, total
			end
		end
		for _, l in node.links do
			local nd = ud + l.cost
			if nd < d[l.to] then
				d[l.to] = nd
				prev[l.to] = u
				prevDoor[l.to] = l.door
			end
		end
	end
	if bestGoal == 0 then
		return nil, math.huge
	end

	local reversed: { Waypoint } = {}
	local cur = bestGoal
	while cur ~= 0 do
		local node = self.nodes[cur]
		table.insert(reversed, { x = node.x, y = node.y, door = prevDoor[cur] })
		cur = prev[cur]
	end
	local path: { Waypoint } = {}
	for i = #reversed, 1, -1 do
		table.insert(path, reversed[i])
	end
	table.insert(path, { x = x1, y = y1 })
	-- Zaten ilk iki nokta arasındaki çizginin üstündeysek geri dönmeyelim (kapı eşiğinde yeniden yol
	-- hesaplanınca ileri geri gidip gelmesin).
	while #path >= 2 do
		local a, b = path[1], path[2]
		local abx, aby = b.x - a.x, b.y - a.y
		local len2 = abx * abx + aby * aby
		if len2 < 1e-6 then
			table.remove(path, 1)
			continue
		end
		local t = ((x0 - a.x) * abx + (y0 - a.y) * aby) / len2
		local px, py = a.x + abx * t, a.y + aby * t
		if t > 0 and t < 1 and dist(px, py, x0, y0) < 0.75 then
			table.remove(path, 1)
		else
			break
		end
	end
	return path, bestTotal
end

-- Yürüyerek uzaklık (ses duvarların arkasından değil, koridorlardan dolaşarak gelir).
function Nav.distance(self: Nav, x0: number, y0: number, x1: number, y1: number): number
	local _, length = self:path(x0, y0, x1, y1)
	return length
end

-- Rastgele bir ağ noktası (gezinmek için). near verilirse o noktaya radius içindekilerden.
function Nav.randomNode(self: Nav, rng: Random, nearX: number?, nearY: number?, radius: number?): Node
	if nearX and nearY and radius then
		local list = {}
		for _, node in self.nodes do
			if dist(node.x, node.y, nearX, nearY) <= radius then
				table.insert(list, node)
			end
		end
		if #list > 0 then
			return list[rng:NextInteger(1, #list)]
		end
	end
	return self.nodes[rng:NextInteger(1, #self.nodes)]
end

-- Kanadın içinde mi (geçitler dahil değil)
function Nav.contains(self: Nav, x: number, y: number): boolean
	local w = self.wing
	return x >= w.x0 and x <= w.x1 and y >= w.y0 and y <= w.y1
end

return Nav
