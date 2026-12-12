-- Yaratıklar: koridorlarda gezen kör "gezgin"ler ve boss odasındaki boss.
--
-- Gezgin görmez, duyar. Ses çıkaran her şey (koşmak, yürümek, kapı açmak, cam kırıkları, dolap aramak...)
-- bir yarıçapta duyulur; ses koridorlardan dolaşarak gelir (duvarın arkasındaki koşu daha uzaktan duyulur gibi değil).
-- Duyunca oraya gider; yüksek ya da yakın sesse koşar. Duymayı bırakınca son duyduğu yerin çevresini arar.
-- Yakalarsa 1 can gider, gezgin bir süre uzaklaşır ve kimseyi duymaz. Dolapta saklanan oyuncuyu bulamaz,
-- ama peşindeyken gözünün önünde dolaba girersen seni oradan çeker.
--
-- Boss kendi odasından çıkmaz, odaya gireni kovalar. Odadaki 3 şalter indirilince sersemler ve anahtar düşer.
-- Hepsi düzen koordinatında (x sağ, y ileri) hesaplanır; model AlignPosition ile o noktaya taşınır.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Remotes = require(Shared:WaitForChild("Remotes"))

local MapLayout = require(script.Parent:WaitForChild("MapLayout"))
local Nav = require(script.Parent:WaitForChild("CreatureNav"))
local CreatureModels = require(script.Parent:WaitForChild("CreatureModels"))

local Creatures = {}
Creatures.__index = Creatures

-- Zaman kaynağı (testlerde değiştirilebilir)
Creatures.clock = os.clock

-- Ses yarıçapları (birim)
Creatures.Noise = {
	Walk = 11,
	Sprint = 42,
	Door = 30,
	Rattle = 22,
	Search = 14,
	Fuse = 26,
	Gate = 60,
	Lever = 35,
	Glass = 38,
	Hide = 9,
}

local SETTINGS = {
	normal = { counts = { 1, 1, 1, 1, 2 }, chase = 14, investigate = 10, wander = 6.5, hearing = 1, grace = 45, boss = 10 },
	hard = { counts = { 1, 1, 2, 2, 2 }, chase = 15, investigate = 11, wander = 7, hearing = 1.15, grace = 30, boss = 11 },
	nightmare = { counts = { 1, 2, 2, 2, 3 }, chase = 16, investigate = 12, wander = 7.5, hearing = 1.3, grace = 20, boss = 12 },
}

local CATCH_DIST = 3.2 -- bu kadar yakındaysan durarak bile kaçamazsın (çarpar)
local CATCH_MOVING = 5.5 -- hareket ediyorsan bu kadar yakında yakalar
local BOSS_CATCH = 4.8
local INVULNERABLE = 4 -- yakalandıktan sonra kaç saniye dokunulmaz
local IGNORE_AFTER_CATCH = 9

type Settings = typeof(SETTINGS.normal)

type Hunter = {
	wing: number,
	nav: Nav.Nav,
	rig: CreatureModels.Rig,
	x: number,
	y: number,
	fx: number,
	fy: number,
	state: string, -- wander | investigate | chase | search | retreat
	path: { Nav.Waypoint }?,
	pathI: number,
	doorDone: { [number]: boolean },
	targetX: number,
	targetY: number,
	dirty: boolean,
	lastRepath: number,
	lastHeard: number,
	waitUntil: number,
	ignoreUntil: number,
	searchUntil: number,
	nextDirector: number,
}

type Obstacle = { x: number, y: number, r: number }

type Boss = {
	wing: number,
	rig: CreatureModels.Rig,
	room: MapLayout.Room,
	x: number,
	y: number,
	fx: number,
	fy: number,
	homeX: number,
	homeY: number,
	obstacles: { Obstacle },
	stunned: boolean,
	waitUntil: number,
}

type PlayerInfo = { player: Player, humanoid: Humanoid, root: BasePart, x: number, y: number, speed: number }

-- map: OpenMap (döngüsel require olmasın diye sadece şu alanları kullanır)
-- origin, layout, players, folder, openDoor(index, doorId) -> boolean, exitHide(player), onBossRoom(player)
export type Creatures = typeof(setmetatable(
	{} :: {
		map: any,
		settings: Settings,
		folder: Folder,
		hunters: { Hunter },
		bosses: { [number]: Boss },
		navs: { [number]: Nav.Nav },
		activated: { [number]: boolean },
		glass: { { x: number, y: number, r: number, part: BasePart? } },
		invulnerable: { [Player]: number },
		glassCooldown: { [Player]: number },
		rng: Random,
		noiseTimer: number,
		connection: RBXScriptConnection?,
		destroyed: boolean,
	},
	Creatures
))

local function dist(ax: number, ay: number, bx: number, by: number): number
	return math.sqrt((ax - bx) ^ 2 + (ay - by) ^ 2)
end

function Creatures.new(map: any, difficulty: string?): Creatures
	local folder = Instance.new("Folder")
	folder.Name = "Creatures"
	folder.Parent = map.folder
	local self = setmetatable({
		map = map,
		settings = SETTINGS[difficulty or "normal"] or SETTINGS.normal,
		folder = folder,
		hunters = {},
		bosses = {},
		navs = {},
		activated = {},
		glass = {},
		invulnerable = {},
		glassCooldown = {},
		rng = Random.new(map.layout.seed + 7),
		noiseTimer = 0,
		connection = nil,
		destroyed = false,
	}, Creatures)
	self.connection = RunService.Heartbeat:Connect(function(dt)
		self:step(dt)
	end)
	return self
end

---------------------------------------------------------------------------
-- Yardımcılar
---------------------------------------------------------------------------

function Creatures.toLayout(self: Creatures, position: Vector3): (number, number)
	local p = self.map.origin:PointToObjectSpace(position)
	return p.X, -p.Z
end

function Creatures.navFor(self: Creatures, index: number): Nav.Nav
	local nav = self.navs[index]
	if not nav then
		nav = Nav.build(self.map.layout.wings[index])
		self.navs[index] = nav
	end
	return nav
end

-- Oyundaki, hayatta ve saklanmayan oyuncular
function Creatures.targets(self: Creatures): { PlayerInfo }
	local list = {}
	for _, player in self.map.players do
		if player.Parent and player:GetAttribute("InGame") and not player:GetAttribute("Hiding") then
			local character = player.Character
			local humanoid = character and character:FindFirstChildOfClass("Humanoid")
			local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
			if humanoid and root and humanoid.Health > 0 then
				local x, y = self:toLayout(root.Position)
				local v = root.AssemblyLinearVelocity
				table.insert(list, {
					player = player,
					humanoid = humanoid,
					root = root,
					x = x,
					y = y,
					speed = math.sqrt(v.X * v.X + v.Z * v.Z),
				})
			end
		end
	end
	return list
end

-- Arada duvar ya da kapalı kapı var mı
function Creatures.clear(self: Creatures, from: Vector3, to: Vector3, ignore: { Instance }): boolean
	if not RaycastParams then
		return true
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = ignore
	local result = workspace:Raycast(from, to - from, params)
	return result == nil
end

local function setPose(self: Creatures, rig: CreatureModels.Rig, x: number, y: number, fx: number, fy: number, drop: number?, tilt: number?)
	local origin = self.map.origin
	local pos = (origin * CFrame.new(x, rig.hipHeight - (drop or 0), -y)).Position
	local dir = origin:VectorToWorldSpace(Vector3.new(fx, 0, -fy))
	local cf = CFrame.lookAt(pos, pos + dir)
	if tilt then
		cf *= CFrame.Angles(math.rad(-tilt), 0, 0)
	end
	rig.align.Position = pos
	rig.alignOrientation.CFrame = cf
end

local function turn(fx: number, fy: number, dx: number, dy: number, rate: number): (number, number)
	local nx, ny = fx + (dx - fx) * math.min(1, rate), fy + (dy - fy) * math.min(1, rate)
	local m = math.sqrt(nx * nx + ny * ny)
	if m < 1e-4 then
		return dx, dy
	end
	return nx / m, ny / m
end

local function spawnRig(self: Creatures, rig: CreatureModels.Rig, x: number, y: number)
	local origin = self.map.origin
	rig.model:PivotTo(origin * CFrame.new(x, rig.hipHeight, -y))
	rig.model.Parent = self.folder
	pcall(function()
		rig.root:SetNetworkOwner(nil)
	end)
end

---------------------------------------------------------------------------
-- Ses
---------------------------------------------------------------------------

function Creatures.noise(self: Creatures, x: number, y: number, radius: number)
	if self.destroyed then
		return
	end
	local now = Creatures.clock()
	for _, h in self.hunters do
		self:hear(h, x, y, radius, now)
	end
end

function Creatures.noiseAt(self: Creatures, position: Vector3, radius: number)
	local x, y = self:toLayout(position)
	self:noise(x, y, radius)
end

function Creatures.hear(self: Creatures, h: Hunter, x: number, y: number, radius: number, now: number)
	if now < h.ignoreUntil or not h.nav:contains(x, y) then
		return
	end
	local r = radius * self.settings.hearing
	if dist(h.x, h.y, x, y) > r then
		return
	end
	local walk = h.nav:distance(h.x, h.y, x, y)
	if walk > r * 1.25 then
		return
	end
	local previous = h.state
	h.lastHeard = now
	h.targetX, h.targetY = x, y
	h.dirty = true
	if radius >= 25 or walk < 14 then
		h.state = "chase"
	elseif h.state ~= "chase" then
		h.state = "investigate"
	end
	if previous == "wander" or previous == "search" or previous == "retreat" then
		h.waitUntil = math.max(h.waitUntil, now + 0.6) -- durup dinler, sonra döner
	end
end

---------------------------------------------------------------------------
-- Gezginler
---------------------------------------------------------------------------

-- Kanattaki gezginleri başlatır (delay saniye sonra). Bir kanat bir kez başlar.
function Creatures.activateWing(self: Creatures, index: number, delay: number?)
	if self.activated[index] or index > #self.map.layout.wings then
		return
	end
	self.activated[index] = true
	local count = self.settings.counts[index] or 1
	task.delay(delay or 0, function()
		if self.destroyed then
			return
		end
		for _ = 1, count do
			self:spawnHunter(index)
		end
	end)
end

function Creatures.grace(self: Creatures): number
	return self.settings.grace
end

function Creatures.spawnHunter(self: Creatures, index: number): Hunter
	local nav = self:navFor(index)
	local wing = self.map.layout.wings[index]
	local entrance = wing.nodes[wing.entranceNode]
	local players = self:targets()
	-- Girişten uzak, oyunculara uzak bir kavşak
	local order = {}
	for id = 1, nav.junctions do
		table.insert(order, id)
	end
	table.sort(order, function(a, b)
		local na, nb = nav.nodes[a], nav.nodes[b]
		return dist(na.x, na.y, entrance.x, entrance.y) > dist(nb.x, nb.y, entrance.x, entrance.y)
	end)
	local spot = nav.nodes[order[self.rng:NextInteger(1, math.min(4, #order))]]
	for _, id in order do
		local node = nav.nodes[id]
		local near = false
		for _, p in players do
			if dist(node.x, node.y, p.x, p.y) < 50 then
				near = true
			end
		end
		if not near and self.rng:NextNumber() < 0.6 then
			spot = node
			break
		end
	end

	local rig = CreatureModels.hunter()
	spawnRig(self, rig, spot.x, spot.y)
	local now = Creatures.clock()
	local h: Hunter = {
		wing = index,
		nav = nav,
		rig = rig,
		x = spot.x,
		y = spot.y,
		fx = 0,
		fy = -1,
		state = "wander",
		path = nil,
		pathI = 1,
		doorDone = {},
		targetX = spot.x,
		targetY = spot.y,
		dirty = false,
		lastRepath = 0,
		lastHeard = 0,
		waitUntil = now + 1,
		ignoreUntil = 0,
		searchUntil = 0,
		nextDirector = now + self.rng:NextNumber(20, 35),
	}
	table.insert(self.hunters, h)
	setPose(self, rig, h.x, h.y, h.fx, h.fy)
	return h
end

local function setGoal(h: Hunter, x: number, y: number): boolean
	local path = h.nav:path(h.x, h.y, x, y)
	if path then
		h.path = path
		h.pathI = 1
		h.doorDone = {}
		return true
	end
	return false
end

-- Yolu bitince ne yapacağına karar verir.
function Creatures.decide(self: Creatures, h: Hunter, now: number)
	local rng = self.rng
	if h.state == "chase" then
		if now - h.lastHeard > 2.5 then
			h.state = "search"
			h.searchUntil = now + 10
		else
			h.waitUntil = now + 0.3 -- son duyduğu yerde dinliyor
			return
		end
	elseif h.state == "investigate" then
		h.state = "search"
		h.searchUntil = now + 7
		h.waitUntil = now + 1.5
		return
	elseif h.state == "retreat" then
		h.state = "wander"
		h.waitUntil = now + 1
		return
	end
	if h.state == "search" then
		if now > h.searchUntil then
			h.state = "wander"
		else
			local node = h.nav:randomNode(rng, h.targetX, h.targetY, 30)
			if setGoal(h, node.x, node.y) then
				return
			end
		end
	end
	-- Gezinme. Ara sıra bir oyuncunun çevresine doğru gider (oyuncular hep güvende hissetmesin).
	h.waitUntil = now + rng:NextNumber(0.5, 2.5)
	if now > h.nextDirector then
		h.nextDirector = now + rng:NextNumber(25, 45)
		local inWing = {}
		for _, p in self:targets() do
			if h.nav:contains(p.x, p.y) then
				table.insert(inWing, p)
			end
		end
		if #inWing > 0 then
			local p = inWing[rng:NextInteger(1, #inWing)]
			local node = h.nav:randomNode(rng, p.x, p.y, 30)
			if setGoal(h, node.x, node.y) then
				return
			end
		end
	end
	for _ = 1, 5 do
		local node = h.nav:randomNode(rng)
		if dist(node.x, node.y, h.x, h.y) > 12 and setGoal(h, node.x, node.y) then
			return
		end
	end
end

function Creatures.updateHunter(self: Creatures, h: Hunter, dt: number, now: number)
	if now < h.waitUntil then
		setPose(self, h.rig, h.x, h.y, h.fx, h.fy)
		return
	end
	local s = self.settings
	local speed = if h.state == "chase"
		then s.chase
		elseif h.state == "investigate" then s.investigate
		elseif h.state == "search" then s.investigate * 0.75
		elseif h.state == "retreat" then s.wander * 1.4
		else s.wander

	if h.dirty and (now - h.lastRepath > 0.35 or not h.path) then
		h.dirty = false
		h.lastRepath = now
		if not setGoal(h, h.targetX, h.targetY) then
			-- Ulaşılamayan yer (ör. boss odası): yakınında aransın
			h.path = nil
			h.state = "search"
			h.searchUntil = now + 6
		end
	end
	if not h.path then
		self:decide(h, now)
		setPose(self, h.rig, h.x, h.y, h.fx, h.fy)
		return
	end

	local path = h.path :: { Nav.Waypoint }
	local wp = path[h.pathI]
	if wp.door and not h.doorDone[h.pathI] then
		h.doorDone[h.pathI] = true
		if self.map:openDoor(h.wing, wp.door) then
			h.waitUntil = now + 0.55 -- kapıyı itip açarken durur
			return
		end
	end
	local dx, dy = wp.x - h.x, wp.y - h.y
	local d = math.sqrt(dx * dx + dy * dy)
	local stepLen = speed * dt
	if d <= stepLen then
		h.x, h.y = wp.x, wp.y
		h.pathI += 1
		if h.pathI > #path then
			h.path = nil
		end
	else
		h.x += dx / d * stepLen
		h.y += dy / d * stepLen
	end
	if d > 0.01 then
		h.fx, h.fy = turn(h.fx, h.fy, dx / d, dy / d, dt * 7)
	end
	setPose(self, h.rig, h.x, h.y, h.fx, h.fy)
end

---------------------------------------------------------------------------
-- Yakalama
---------------------------------------------------------------------------

function Creatures.hurt(self: Creatures, player: Player, humanoid: Humanoid, model: Model)
	local now = Creatures.clock()
	self.invulnerable[player] = now + INVULNERABLE
	humanoid.Health = math.max(0, humanoid.Health - 1)
	Remotes.get("Caught"):FireClient(player, model)
end

local function farFrom(self: Creatures, h: Hunter, x: number, y: number)
	for _ = 1, 12 do
		local node = h.nav:randomNode(self.rng)
		if dist(node.x, node.y, x, y) > 45 and setGoal(h, node.x, node.y) then
			return
		end
	end
	local node = h.nav:randomNode(self.rng)
	setGoal(h, node.x, node.y)
end

function Creatures.catchWith(self: Creatures, h: Hunter, p: PlayerInfo)
	local now = Creatures.clock()
	self:hurt(p.player, p.humanoid, h.rig.model)
	h.state = "retreat"
	h.ignoreUntil = now + IGNORE_AFTER_CATCH
	h.waitUntil = now + 1.4
	h.dirty = false
	farFrom(self, h, p.x, p.y)
end

function Creatures.checkCatches(self: Creatures, players: { PlayerInfo }, now: number)
	for _, h in self.hunters do
		if h.state ~= "retreat" and now >= h.ignoreUntil then
			for _, p in players do
				if (self.invulnerable[p.player] or 0) < now then
					local d = dist(h.x, h.y, p.x, p.y)
					if d < CATCH_DIST or (d < CATCH_MOVING and p.speed > 3) then
						local from = h.rig.head.Position
						if self:clear(from, p.root.Position, { self.folder, p.player.Character :: Instance }) then
							self:catchWith(h, p)
							break
						end
					end
				end
			end
		end
	end
end

-- Oyuncu dolaba girdi. Peşindeki gezgin yakındaysa dolaptan çeker.
function Creatures.onHide(self: Creatures, player: Player, position: Vector3)
	local x, y = self:toLayout(position)
	local now = Creatures.clock()
	self:noise(x, y, Creatures.Noise.Hide)
	for _, h in self.hunters do
		if (h.state == "chase" or h.state == "investigate") and now - h.lastHeard < 4 and dist(h.x, h.y, x, y) < 10 then
			setGoal(h, x, y)
			task.delay(0.9, function()
				if self.destroyed or not player.Parent or not player:GetAttribute("Hiding") then
					return
				end
				self.map:exitHide(player)
				local character = player.Character
				local humanoid = character and character:FindFirstChildOfClass("Humanoid")
				if humanoid and humanoid.Health > 0 then
					self:hurt(player, humanoid, h.rig.model)
				end
				h.state = "retreat"
				h.ignoreUntil = Creatures.clock() + IGNORE_AFTER_CATCH
				h.waitUntil = Creatures.clock() + 1.4
				farFrom(self, h, x, y)
			end)
			return
		end
	end
end

---------------------------------------------------------------------------
-- Boss
---------------------------------------------------------------------------

-- obstacles: odadaki sütun ve kürsü (boss etrafından dolaşır)
function Creatures.addBoss(self: Creatures, index: number, room: MapLayout.Room, obstacles: { Obstacle })
	if self.bosses[index] then
		return
	end
	local wing = self.map.layout.wings[index]
	local rig = CreatureModels.boss(CreatureModels.BossCoats[wing.theme] or CreatureModels.BossCoats.office)
	local cx, cy = (room.x0 + room.x1) / 2, (room.y0 + room.y1) / 2
	local homeX, homeY = cx, cy - 5
	spawnRig(self, rig, homeX, homeY)
	local boss: Boss = {
		wing = index,
		rig = rig,
		room = room,
		x = homeX,
		y = homeY,
		fx = 0,
		fy = -1,
		homeX = homeX,
		homeY = homeY,
		obstacles = obstacles,
		stunned = false,
		waitUntil = 0,
	}
	self.bosses[index] = boss
	setPose(self, rig, boss.x, boss.y, boss.fx, boss.fy)
end

local function inRoom(room: MapLayout.Room, x: number, y: number, pad: number): boolean
	return x > room.x0 + pad and x < room.x1 - pad and y > room.y0 + pad and y < room.y1 - pad
end

function Creatures.updateBoss(self: Creatures, b: Boss, dt: number, now: number, players: { PlayerInfo })
	if b.stunned then
		return
	end
	if now < b.waitUntil then
		setPose(self, b.rig, b.x, b.y, b.fx, b.fy)
		return
	end
	local target: PlayerInfo? = nil
	local best = math.huge
	for _, p in players do
		if inRoom(b.room, p.x, p.y, 0.3) then
			self.map:onBossRoom(p.player)
			local d = dist(b.x, b.y, p.x, p.y)
			if d < best then
				target, best = p, d
			end
		end
	end

	local gx, gy, speed = b.homeX, b.homeY, 5
	if target then
		gx, gy, speed = target.x, target.y, self.settings.boss
	end
	local dx, dy = gx - b.x, gy - b.y
	local d = math.sqrt(dx * dx + dy * dy)
	if d > 0.2 then
		local stepLen = math.min(d, speed * dt)
		local nx, ny = b.x + dx / d * stepLen, b.y + dy / d * stepLen
		-- Sütunların etrafından kayar
		for _, o in b.obstacles do
			local ox, oy = nx - o.x, ny - o.y
			local od = math.sqrt(ox * ox + oy * oy)
			local minD = o.r + 1.3
			if od < minD then
				if od < 1e-3 then
					ox, oy, od = 1, 0, 1
				end
				nx, ny = o.x + ox / od * minD, o.y + oy / od * minD
			end
		end
		local pad = 2.2
		b.x = math.clamp(nx, b.room.x0 + pad, b.room.x1 - pad)
		b.y = math.clamp(ny, b.room.y0 + pad, b.room.y1 - pad)
		b.fx, b.fy = turn(b.fx, b.fy, dx / d, dy / d, dt * 5)
	end
	setPose(self, b.rig, b.x, b.y, b.fx, b.fy)

	if target and best < BOSS_CATCH and (self.invulnerable[target.player] or 0) < now then
		self:hurt(target.player, target.humanoid, b.rig.model)
		b.waitUntil = now + 2.5 -- kükrer
	end
end

-- Şalterler indirildi: boss çöker, anahtarın düşeceği dünya konumunu döndürür.
function Creatures.stunBoss(self: Creatures, index: number): Vector3?
	local b = self.bosses[index]
	if not b or b.stunned then
		return nil
	end
	b.stunned = true
	b.rig.model:SetAttribute("Stunned", true)
	setPose(self, b.rig, b.x, b.y, b.fx, b.fy, 2.6, 35)
	local glow = b.rig.head:FindFirstChild("Glow")
	if glow and glow:IsA("Light") then
		glow.Enabled = false
	end
	for _, d in b.rig.model:GetDescendants() do
		if d:IsA("BasePart") and d.Name == "Eye" then
			d.Material = Enum.Material.SmoothPlastic
			d.Color = Color3.fromRGB(40, 10, 10)
		end
	end
	if b.rig.key then
		b.rig.key.Transparency = 1
	end
	local front = (self.map.origin * CFrame.new(b.x + b.fx * 3, 0.3, -(b.y + b.fy * 3))).Position
	return front
end

function Creatures.bossRoomOf(self: Creatures, index: number): MapLayout.Room?
	local b = self.bosses[index]
	return b and b.room
end

---------------------------------------------------------------------------
-- Cam kırıkları (küçük tehlike): üstünden geçmek çok ses çıkarır
---------------------------------------------------------------------------

function Creatures.addGlass(self: Creatures, x: number, y: number, r: number, part: BasePart?)
	table.insert(self.glass, { x = x, y = y, r = r, part = part })
end

local function playAt(part: BasePart?, name: string)
	local id = Config.Sounds[name]
	if part and typeof(id) == "string" and id ~= "" then
		local sound = Instance.new("Sound")
		sound.SoundId = id
		sound.RollOffMaxDistance = 60
		sound.Parent = part
		sound:Play()
		sound.Ended:Once(function()
			sound:Destroy()
		end)
	end
end

function Creatures.footsteps(self: Creatures, players: { PlayerInfo }, now: number)
	for _, p in players do
		local radius = 0
		if p.speed > 16 then
			radius = Creatures.Noise.Sprint
		elseif p.speed > 4 then
			radius = Creatures.Noise.Walk
		end
		if p.speed > 2 and now > (self.glassCooldown[p.player] or 0) then
			for _, g in self.glass do
				if dist(p.x, p.y, g.x, g.y) < g.r then
					self.glassCooldown[p.player] = now + 1
					radius = math.max(radius, Creatures.Noise.Glass)
					Remotes.get("Noise"):FireClient(p.player, "Glass")
					playAt(g.part, "Glass")
					break
				end
			end
		end
		if radius > 0 then
			self:noise(p.x, p.y, radius)
		end
	end
end

---------------------------------------------------------------------------
-- Döngü
---------------------------------------------------------------------------

function Creatures.step(self: Creatures, dt: number)
	if self.destroyed then
		return
	end
	dt = math.min(dt, 0.1)
	local now = Creatures.clock()
	local players = self:targets()
	self.noiseTimer += dt
	if self.noiseTimer >= 0.25 then
		self.noiseTimer = 0
		self:footsteps(players, now)
	end
	for _, h in self.hunters do
		self:updateHunter(h, dt, now)
	end
	for _, b in self.bosses do
		self:updateBoss(b, dt, now, players)
	end
	self:checkCatches(players, now)
end

function Creatures.removePlayer(self: Creatures, player: Player)
	self.invulnerable[player] = nil
	self.glassCooldown[player] = nil
end

function Creatures.destroy(self: Creatures)
	self.destroyed = true
	if self.connection then
		self.connection:Disconnect()
		self.connection = nil
	end
	self.folder:Destroy()
end

return Creatures
