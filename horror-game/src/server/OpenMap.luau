-- Bir oyunun açık haritası: düzeni üretir, kanatları kurar ve haritadaki her etkileşimi yönetir.
-- Kanatlar sırayla açılır: anahtar bulunur -> kanadın çıkış kapısı açılır -> sıradaki kanat.
-- Anahtar türleri: "search" (bir dolapta saklı), "puzzle" (3 sigorta bul, sigorta kutusuna tak, dolap açılır),
-- "boss" (boss'un boynunda; odadaki 3 şalter indirilince boss sersemler, anahtar düşer).
-- Yaratıklar (Creatures) sesle avlanır: kapılar, dolaplar, sigorta, şalter ve büyük kapı ses çıkarır.
-- Dolaplara (locker) saklanılabilir.
-- Anahtar ve sigortalar takımın ortak malıdır. Takımın durumu oyunculara özellik (attribute) olarak yazılır.
-- Performans için başta sadece başlangıç odası ve ilk iki kanat kurulur; bir kanat kapısı açılınca iki ilerisi kurulur.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Remotes = require(Shared:WaitForChild("Remotes"))

local MapLayout = require(script.Parent:WaitForChild("MapLayout"))
local WingBuilder = require(script.Parent:WaitForChild("WingBuilder"))
local Decor = require(script.Parent:WaitForChild("WingDecor"))
local Creatures = require(script.Parent:WaitForChild("Creatures"))

local Noise = Creatures.Noise

local C = MapLayout.Constants
local WINGS = C.Wings
local FUSES_NEEDED = 3
local LEVERS_NEEDED = 3
local BATTERY_CHANCE = 0.18
local BATTERY_AMOUNT = 35

-- Tabelalarda iki dil birden yazar (sunucu oyuncunun dilini bilmez).
local SIGN_NAMES = {
	ward = "KOĞUŞ / WARD",
	morgue = "MORG / MORGUE",
	lab = "LABORATUVAR / LAB",
	basement = "BODRUM / BASEMENT",
	office = "BAŞHEKİMLİK / CHIEF'S OFFICE",
}

type WingState = {
	built: WingBuilder.Built?,
	keyFound: boolean,
	gateOpen: boolean,
	fusesHeld: number,
	fusesInserted: number,
	powered: boolean,
	levers: number,
}

type Hidden = { hide: WingBuilder.BuiltPickup, saved: { [Instance]: number }, died: RBXScriptConnection }

local OpenMap = {}
OpenMap.__index = OpenMap

export type OpenMap = typeof(setmetatable(
	{} :: {
		origin: CFrame,
		folder: Folder,
		layout: MapLayout.Layout,
		ctx: WingBuilder.Ctx,
		players: { Player },
		states: { WingState },
		frontier: number, -- takımın ulaştığı en ileri kanat (WINGS + 1 = final odası)
		finaleBuilt: boolean,
		won: boolean,
		destroyed: boolean,
		onWin: (() -> ())?,
		creatures: Creatures.Creatures,
		doorOpeners: { [number]: { [number]: (byCreature: boolean) -> boolean } },
		hidden: { [Player]: Hidden },
		bossSeen: { [Player]: boolean },
	},
	OpenMap
))

function OpenMap.new(origin: CFrame, name: string, seed: number, players: { Player }, difficulty: string?): OpenMap
	local folder = Instance.new("Folder")
	folder.Name = name
	folder.Parent = workspace
	local states = {}
	for i = 1, WINGS do
		states[i] = { built = nil, keyFound = false, gateOpen = false, fusesHeld = 0, fusesInserted = 0, powered = false, levers = 0 }
	end
	local self = setmetatable({
		origin = origin,
		folder = folder,
		layout = MapLayout.generate(seed),
		ctx = { origin = origin, rng = Random.new(seed), count = 0 },
		players = players,
		states = states,
		frontier = 1,
		finaleBuilt = false,
		won = false,
		destroyed = false,
		onWin = nil,
		creatures = nil :: any,
		doorOpeners = {},
		hidden = {},
		bossSeen = {},
	}, OpenMap)
	self.creatures = Creatures.new(self, difficulty)
	return self
end

---------------------------------------------------------------------------
-- Yardımcılar
---------------------------------------------------------------------------

function OpenMap.toLayout(self: OpenMap, position: Vector3): (number, number)
	local p = self.origin:PointToObjectSpace(position)
	return p.X, -p.Z
end

function OpenMap.spawnAt(self: OpenMap, x: number, y: number): CFrame
	local pos = (self.origin * CFrame.new(x, 3.5, -y)).Position
	local forward = self.origin:VectorToWorldSpace(Vector3.new(0, 0, -1))
	return CFrame.lookAt(pos, pos + forward)
end

function OpenMap.notifyAll(self: OpenMap, key: string, value: string?)
	for _, player in self.players do
		if player.Parent and player:GetAttribute("InGame") then
			Remotes.get("Notify"):FireClient(player, key, value)
		end
	end
end

local function notify(player: Player, key: string, value: string?)
	Remotes.get("Notify"):FireClient(player, key, value)
end

local function playSound(part: BasePart, name: string)
	local id = Config.Sounds[name]
	if typeof(id) == "string" and id ~= "" then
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

-- Kilitli kapının sarsılması
local function rattle(panel: BasePart)
	if panel:GetAttribute("Rattling") then
		return
	end
	panel:SetAttribute("Rattling", true)
	playSound(panel, "DoorLocked")
	local base = panel.CFrame
	task.spawn(function()
		for _ = 1, 3 do
			panel.CFrame = base * CFrame.new(0, 0, 0.1)
			task.wait(0.04)
			panel.CFrame = base * CFrame.new(0, 0, -0.1)
			task.wait(0.04)
		end
		panel.CFrame = base
		panel:SetAttribute("Rattling", nil)
	end)
end

-- Menteşe etrafında döndürür (kapılar, dolap kapağı)
local function swing(panel: BasePart, hinge: CFrame, degrees: number, duration: number)
	local offset = hinge:ToObjectSpace(panel.CFrame)
	local angle = Instance.new("NumberValue")
	angle.Changed:Connect(function(value)
		if panel.Parent then
			panel.CFrame = hinge * CFrame.Angles(0, math.rad(value), 0) * offset
		end
	end)
	local tween = TweenService:Create(angle, TweenInfo.new(duration, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Value = degrees })
	tween.Completed:Once(function()
		angle:Destroy()
	end)
	tween:Play()
end

-- Takımın durumunu oyunculara yazar; ekrandaki görev yazısı bunları okur.
function OpenMap.updateAttributes(self: OpenMap)
	local index = math.min(self.frontier, WINGS)
	local wing = self.layout.wings[index]
	local state = self.states[index]
	local final = self.frontier > WINGS
	for _, player in self.players do
		if player.Parent then
			player:SetAttribute("MapWing", self.frontier)
			player:SetAttribute("MapWingCount", WINGS)
			player:SetAttribute("MapWingName", if final then "Finale" else Decor.Themes[wing.theme].nameKey)
			player:SetAttribute("MapKey", state.keyFound)
			player:SetAttribute("MapFusesNeeded", if wing.keyType == "puzzle" and not state.powered and not final then FUSES_NEEDED else 0)
			player:SetAttribute("MapFusesInserted", state.fusesInserted)
			player:SetAttribute("MapFusesHeld", state.fusesHeld)
			player:SetAttribute("MapLeversNeeded", if wing.keyType == "boss" and not final then LEVERS_NEEDED else 0)
			player:SetAttribute("MapLevers", state.levers)
		end
	end
end

local function clearAttributes(player: Player)
	for _, name in { "MapWing", "MapWingCount", "MapWingName", "MapKey", "MapFusesNeeded", "MapFusesInserted", "MapFusesHeld", "MapLeversNeeded", "MapLevers" } do
		player:SetAttribute(name, nil)
	end
end

---------------------------------------------------------------------------
-- Etkileşimler
---------------------------------------------------------------------------

function OpenMap.foundKey(self: OpenMap, index: number, player: Player)
	local state = self.states[index]
	if state.keyFound then
		return
	end
	state.keyFound = true
	local built = state.built
	if built and built.gate then
		built.gate.light.Color = Color3.fromRGB(60, 220, 90)
	end
	self:notifyAll("KeyFound", player.DisplayName)
	self:updateAttributes()
end

function OpenMap.wireDoors(self: OpenMap, index: number, built: WingBuilder.Built)
	local openers = {}
	self.doorOpeners[index] = openers
	for _, d in built.doors do
		local panel, prompt = d.panel, d.prompt
		if d.door.fake then
			prompt.Triggered:Connect(function(player)
				rattle(panel)
				notify(player, "DoorLocked")
				self.creatures:noiseAt(panel.Position, Noise.Rattle)
			end)
		else
			-- Kapıyı açar; zaten açıksa false döner. Yaratık daha hızlı iter.
			local function open(byCreature: boolean): boolean
				if panel:GetAttribute("Open") or self.destroyed then
					return false
				end
				panel:SetAttribute("Open", true)
				prompt.Enabled = false
				panel.CanCollide = false
				playSound(panel, "DoorOpen")
				swing(panel, d.cframe * CFrame.new(-C.DoorWidth / 2, C.DoorHeight / 2, 0), 100, if byCreature then 0.35 else 0.7)
				return true
			end
			openers[d.door.id] = open
			prompt.Triggered:Connect(function()
				if open(false) then
					self.creatures:noiseAt(panel.Position, Noise.Door)
				end
			end)
		end
	end
end

-- Yaratıklar için: kanattaki kapıyı açar (kapalıysa true).
function OpenMap.openDoor(self: OpenMap, index: number, doorId: number): boolean
	local openers = self.doorOpeners[index]
	local open = openers and openers[doorId]
	if open then
		return open(true)
	end
	return false
end

---------------------------------------------------------------------------
-- Saklanma
---------------------------------------------------------------------------

function OpenMap.enterHide(self: OpenMap, player: Player, hide: WingBuilder.BuiltPickup)
	local part = hide.part
	if self.destroyed or self.hidden[player] or not part.Parent then
		return
	end
	if part:GetAttribute("Occupied") then
		notify(player, "HideFull")
		return
	end
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not character or not humanoid or not root or humanoid.Health <= 0 then
		return
	end
	part:SetAttribute("Occupied", true)
	hide.prompt.Enabled = false
	-- Karakter dolabın içinde: başkaları görmesin
	local saved = {}
	for _, d in character:GetDescendants() do
		if d:IsA("BasePart") or d:IsA("Decal") then
			saved[d] = d.Transparency
			d.Transparency = 1
		end
	end
	root.Anchored = true
	character:PivotTo(part.CFrame * CFrame.new(0, -part.Size.Y / 2 + 3, 0))
	player:SetAttribute("FlashlightOn", false)
	player:SetAttribute("Hiding", true)
	local died = humanoid.Died:Once(function()
		self:exitHide(player)
	end)
	self.hidden[player] = { hide = hide, saved = saved, died = died }
	Remotes.get("Hide"):FireClient(player, true, part)
	self.creatures:onHide(player, part.Position)
end

function OpenMap.exitHide(self: OpenMap, player: Player)
	local h = self.hidden[player]
	if not h then
		return
	end
	self.hidden[player] = nil
	h.died:Disconnect()
	for d, transparency in h.saved do
		if d.Parent then
			(d :: any).Transparency = transparency
		end
	end
	if player.Parent then
		player:SetAttribute("Hiding", nil)
	end
	local part = h.hide.part
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if root then
		root.Anchored = false
	end
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if character and humanoid and humanoid.Health > 0 and part.Parent then
		character:PivotTo(part.CFrame * CFrame.new(0, -part.Size.Y / 2 + 3, -(part.Size.Z / 2 + 1.6)))
	end
	if player.Parent then
		Remotes.get("Hide"):FireClient(player, false)
	end
	task.delay(0.6, function()
		if part.Parent and not self.destroyed then
			part:SetAttribute("Occupied", nil)
			h.hide.prompt.Enabled = true
		end
	end)
end

-- Boss odasına ilk girişte ipucu
function OpenMap.onBossRoom(self: OpenMap, player: Player)
	if not self.bossSeen[player] then
		self.bossSeen[player] = true
		notify(player, "BossHint")
	end
end

function OpenMap.wireWing(self: OpenMap, index: number, built: WingBuilder.Built)
	local wing = self.layout.wings[index]
	local state = self.states[index]
	local rng = Random.new(self.layout.seed + index * 131)
	self:wireDoors(index, built)

	-- Dolapların içi: anahtar (arama kanadında, anahtar odasındaki bir dolap), pil ya da boş
	local loot: { [BasePart]: string } = {}
	local keyCandidates = {}
	for _, c in built.containers do
		loot[c.part] = if rng:NextNumber() < BATTERY_CHANCE then "battery" else "empty"
		if wing.keyType == "search" and c.room == wing.keyRoom then
			table.insert(keyCandidates, c.part)
		end
	end
	if #keyCandidates > 0 then
		loot[keyCandidates[rng:NextInteger(1, #keyCandidates)]] = "key"
	end
	for _, c in built.containers do
		c.prompt.Triggered:Connect(function(player)
			if c.part:GetAttribute("Searched") then
				return
			end
			c.part:SetAttribute("Searched", true)
			c.prompt.Enabled = false
			c.part.Color = c.part.Color:Lerp(Color3.new(0, 0, 0), 0.25) -- aranmış dolap biraz kararır
			playSound(c.part, "Search")
			self.creatures:noiseAt(c.part.Position, Noise.Search)
			local item = loot[c.part]
			if item == "key" then
				self:foundKey(index, player)
			elseif item == "battery" then
				local battery = math.min(Config.BatteryMax, (player:GetAttribute("Battery") or 0) + BATTERY_AMOUNT)
				player:SetAttribute("Battery", battery)
				notify(player, "BatteryFound", tostring(BATTERY_AMOUNT))
			else
				notify(player, "Empty")
			end
		end)
	end

	-- Sigortalar
	for _, f in built.fuses do
		f.prompt.Triggered:Connect(function(player)
			if not f.part.Parent then
				return
			end
			f.part:Destroy()
			state.fusesHeld += 1
			self:notifyAll("FuseFound", player.DisplayName)
			self:updateAttributes()
		end)
	end
	local box = built.fuseBox
	if box then
		box.prompt.Triggered:Connect(function(player)
			if state.powered then
				return
			end
			if state.fusesHeld == 0 then
				rattle(box.part)
				notify(player, "NoFuse", `{state.fusesInserted}/{FUSES_NEEDED}`)
				return
			end
			state.fusesInserted += state.fusesHeld
			state.fusesHeld = 0
			box.counter.Text = `{state.fusesInserted} / {FUSES_NEEDED}`
			playSound(box.part, "Fuse")
			self.creatures:noiseAt(box.part.Position, Noise.Fuse)
			if state.fusesInserted >= FUSES_NEEDED then
				state.powered = true
				box.prompt.Enabled = false
				box.light.Color = Color3.fromRGB(60, 220, 90)
				swing(box.cabinetDoor, box.hinge, 110, 1)
				if built.key then
					built.key.prompt.Enabled = true
				end
				self:notifyAll("PowerRestored")
			else
				self:notifyAll("FusesInserted", `{state.fusesInserted}/{FUSES_NEEDED}`)
			end
			self:updateAttributes()
		end)
	end

	-- Anahtar (sigorta dolabında)
	local function wireKey(key: WingBuilder.BuiltPickup)
		key.prompt.Triggered:Connect(function(player)
			if key.part.Parent then
				key.part:Destroy()
				self:foundKey(index, player)
			end
		end)
	end
	if built.key then
		wireKey(built.key)
	end

	-- Dolaplara saklanma
	for _, hide in built.hides do
		hide.prompt.Triggered:Connect(function(player)
			self:enterHide(player, hide)
		end)
	end

	-- Cam kırıkları
	for _, g in built.glass do
		self.creatures:addGlass(g.x, g.y, g.r, g.part)
	end

	-- Boss ve şalterler
	local boss = built.boss
	if boss then
		self.creatures:addBoss(index, boss.room, boss.obstacles)
		for _, lever in boss.levers do
			lever.prompt.Triggered:Connect(function(player)
				if lever.part:GetAttribute("Pulled") or self.destroyed then
					return
				end
				lever.part:SetAttribute("Pulled", true)
				lever.prompt.Enabled = false
				lever.light.Color = Color3.fromRGB(60, 220, 90)
				local offset = CFrame.Angles(math.rad(-20), 0, 0) * CFrame.new(0, 0.75, 0)
				local down = lever.hinge * CFrame.Angles(math.rad(-160), 0, 0) * CFrame.new(0, 0.75, 0)
				lever.handle.CFrame = lever.hinge * offset
				TweenService:Create(lever.handle, TweenInfo.new(0.35, Enum.EasingStyle.Back), { CFrame = down }):Play()
				playSound(lever.part, "Lever")
				self.creatures:noiseAt(lever.part.Position, Noise.Lever)
				state.levers += 1
				if state.levers >= LEVERS_NEEDED then
					local drop = self.creatures:stunBoss(index)
					if drop and not self.destroyed then
						local key = WingBuilder.makeKey(built.model, CFrame.new(drop) * CFrame.Angles(0, math.rad(35), 0))
						wireKey(key)
					end
					self:notifyAll("BossStunned")
				else
					self:notifyAll("LeverPulled", `{state.levers}/{LEVERS_NEEDED}`)
				end
				self:updateAttributes()
			end)
		end
	end

	-- Kat planları
	for _, plan in built.plans do
		plan.prompt.Triggered:Connect(function(player)
			local x, y = self:toLayout(plan.part.Position)
			Remotes.get("ShowPlan"):FireClient(player, WingBuilder.planData(wing, x, y))
		end)
	end

	-- Kanadın çıkış kapısı
	local gate = built.gate
	if gate then
		gate.prompt.Triggered:Connect(function(player)
			if state.gateOpen or self.destroyed then
				return
			end
			if not state.keyFound then
				rattle(gate.left)
				rattle(gate.right)
				notify(player, "GateLocked")
				return
			end
			state.gateOpen = true
			gate.prompt.Enabled = false
			gate.left.CanCollide = false
			gate.right.CanCollide = false
			gate.light.Material = Enum.Material.SmoothPlastic
			playSound(gate.left, "GateOpen")
			self.creatures:noiseAt(gate.left.Position, Noise.Gate)
			local half = (C.PassageWidth - 1) / 2
			local info = TweenInfo.new(1.6, Enum.EasingStyle.Quad, Enum.EasingDirection.InOut)
			TweenService:Create(gate.left, info, { CFrame = gate.left.CFrame * CFrame.new(-half, 0, 0) }):Play()
			TweenService:Create(gate.right, info, { CFrame = gate.right.CFrame * CFrame.new(half, 0, 0) }):Play()

			self.frontier = math.max(self.frontier, index + 1)
			self.creatures:activateWing(index + 1, 3)
			if index < WINGS then
				self:notifyAll("NewWing", "@" .. Decor.Themes[self.layout.wings[index + 1].theme].nameKey)
			else
				self:notifyAll("NewWing", "@Finale")
			end
			self:updateAttributes()
			task.spawn(function()
				self:buildWing(index + 2)
			end)
		end)
	end
end

---------------------------------------------------------------------------
-- Kurulum
---------------------------------------------------------------------------

-- index <= WINGS: kanat; WINGS + 1: final odası. Zaten kuruluysa bir şey yapmaz.
function OpenMap.buildWing(self: OpenMap, index: number)
	if self.destroyed then
		return
	end
	if index == WINGS + 1 then
		if self.finaleBuilt then
			return
		end
		self.finaleBuilt = true
		local built = WingBuilder.buildFinale(self.ctx, self.layout.finale)
		local exit = built.exit
		if exit then
			exit.prompt.Triggered:Connect(function()
				if self.won or self.destroyed then
					return
				end
				self.won = true
				exit.prompt.Enabled = false
				local callback = self.onWin
				if callback then
					task.spawn(callback)
				end
			end)
		end
		built.model.Parent = self.folder
		return
	end
	local state = self.states[index]
	if index > WINGS or state.built then
		return
	end
	local wing = self.layout.wings[index]
	local nextName = if index < WINGS
		then `{self.layout.wings[index + 1].letter} · {SIGN_NAMES[self.layout.wings[index + 1].theme]}`
		else "ÇIKIŞ / EXIT"
	local entranceName = `{wing.letter} · {SIGN_NAMES[wing.theme]}`
	local built = WingBuilder.buildWing(self.ctx, wing, nextName, entranceName)
	state.built = built
	self:wireWing(index, built)
	if self.destroyed then
		built.model:Destroy()
		return
	end
	built.model.Parent = self.folder
end

-- Başlangıç odasını ve ilk iki kanadı kurar. Doğma noktasını döndürür.
function OpenMap.start(self: OpenMap): CFrame
	local start = WingBuilder.buildStart(self.ctx, self.layout.start)
	start.model.Parent = self.folder
	self:buildWing(1)
	self:buildWing(2)
	self:updateAttributes()
	self.creatures:activateWing(1, self.creatures:grace())
	local s = self.layout.startSpawn
	return self:spawnAt(s.x, s.y)
end

-- Ölen oyuncu öldüğü kanadın girişinde doğar.
function OpenMap.respawnCFrame(self: OpenMap, position: Vector3?): CFrame
	local index = 1
	if position then
		local _, y = self:toLayout(position)
		index = MapLayout.wingAt(self.layout, y)
	end
	local wing = self.layout.wings[index]
	return self:spawnAt(wing.spawn.x, wing.spawn.y)
end

function OpenMap.removePlayer(self: OpenMap, player: Player)
	self:exitHide(player)
	self.creatures:removePlayer(player)
	local i = table.find(self.players, player)
	if i then
		table.remove(self.players, i)
	end
	if player.Parent then
		clearAttributes(player)
	end
end

function OpenMap.destroy(self: OpenMap)
	for player in self.hidden do
		self:exitHide(player)
	end
	self.destroyed = true
	self.creatures:destroy()
	for _, player in self.players do
		if player.Parent then
			clearAttributes(player)
		end
	end
	self.folder:Destroy()
end

return OpenMap
