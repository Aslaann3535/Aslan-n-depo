-- Bir oyunun açık haritası: düzeni üretir, kanatları kurar ve haritadaki her etkileşimi yönetir.
-- Kanatlar sırayla açılır: anahtar bulunur -> kanadın çıkış kapısı açılır -> sıradaki kanat.
-- Anahtar türleri: "search" (bir dolapta saklı), "puzzle" (3 sigorta bul, sigorta kutusuna tak, dolap açılır),
-- "boss" (boss odasındaki masada; yaratıklar gelince boss'u yenince düşecek).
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

local C = MapLayout.Constants
local WINGS = C.Wings
local FUSES_NEEDED = 3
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
}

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
	},
	OpenMap
))

function OpenMap.new(origin: CFrame, name: string, seed: number, players: { Player }): OpenMap
	local folder = Instance.new("Folder")
	folder.Name = name
	folder.Parent = workspace
	local states = {}
	for i = 1, WINGS do
		states[i] = { built = nil, keyFound = false, gateOpen = false, fusesHeld = 0, fusesInserted = 0, powered = false }
	end
	return setmetatable({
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
	}, OpenMap)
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
		end
	end
end

local function clearAttributes(player: Player)
	for _, name in { "MapWing", "MapWingCount", "MapWingName", "MapKey", "MapFusesNeeded", "MapFusesInserted", "MapFusesHeld" } do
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

function OpenMap.wireDoors(self: OpenMap, built: WingBuilder.Built)
	for _, d in built.doors do
		local panel, prompt = d.panel, d.prompt
		if d.door.fake then
			prompt.Triggered:Connect(function(player)
				rattle(panel)
				notify(player, "DoorLocked")
			end)
		else
			prompt.Triggered:Connect(function()
				if panel:GetAttribute("Open") or self.destroyed then
					return
				end
				panel:SetAttribute("Open", true)
				prompt.Enabled = false
				panel.CanCollide = false
				playSound(panel, "DoorOpen")
				swing(panel, d.cframe * CFrame.new(-C.DoorWidth / 2, C.DoorHeight / 2, 0), 100, 0.7)
			end)
		end
	end
end

function OpenMap.wireWing(self: OpenMap, index: number, built: WingBuilder.Built)
	local wing = self.layout.wings[index]
	local state = self.states[index]
	local rng = Random.new(self.layout.seed + index * 131)
	self:wireDoors(built)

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

	-- Anahtar (boss odasında ya da sigorta dolabında)
	local key = built.key
	if key then
		key.prompt.Triggered:Connect(function(player)
			if key.part.Parent then
				key.part:Destroy()
				self:foundKey(index, player)
			end
		end)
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
			local half = (C.PassageWidth - 1) / 2
			local info = TweenInfo.new(1.6, Enum.EasingStyle.Quad, Enum.EasingDirection.InOut)
			TweenService:Create(gate.left, info, { CFrame = gate.left.CFrame * CFrame.new(-half, 0, 0) }):Play()
			TweenService:Create(gate.right, info, { CFrame = gate.right.CFrame * CFrame.new(half, 0, 0) }):Play()

			self.frontier = math.max(self.frontier, index + 1)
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
	local i = table.find(self.players, player)
	if i then
		table.remove(self.players, i)
	end
	if player.Parent then
		clearAttributes(player)
	end
end

function OpenMap.destroy(self: OpenMap)
	self.destroyed = true
	for _, player in self.players do
		if player.Parent then
			clearAttributes(player)
		end
	end
	self.folder:Destroy()
end

return OpenMap
