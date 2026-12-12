-- Rastgele oda dizisi (geçici harita: açık harita üretici gelene kadar). Her oyunun kendi üreticisi vardır:
-- RoomGenerator.new(origin) ile kurulur, odalar origin'den başlar. Böylece aynı sunucuda birden fazla oyun çalışabilir.
-- Her oda bir öncekinin çıkış kapısına eklenir; çıkış önde, solda ya da sağda olabilir.
-- Kurallar: yeni oda hâlâ duran son odaların alanına taşmaz. Yol mümkünse geri (+Z) dönmez.
-- Yer bulunamazsa önce başka bir oda türü, sonra dar bir koridor denenir.
-- Bir kapı açılınca bir sonraki oda önceden kurulur, RoomsBehind'dan eski odalar silinir.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))
local Builder = require(script.Parent:WaitForChild("Builder"))
local Templates = require(script.Parent:WaitForChild("RoomTemplates"))

type Spec = {
	index: number,
	kind: string,
	width: number,
	length: number,
	height: number,
}

type Box = { min: Vector3, max: Vector3 }

type RoomData = {
	model: Model,
	origin: CFrame,
	spec: Spec,
	box: Box,
	exitCFrame: CFrame?,
	nextSpec: Spec?,
}

local WALL_T = 1
local RECENT = Config.RoomsBehind + 3 -- çakışma kontrolünde bakılan son oda sayısı (eskiler zaten silinir)

local RoomGenerator = {}
RoomGenerator.__index = RoomGenerator

export type RoomGenerator = typeof(setmetatable(
	{} :: {
		origin: CFrame,
		folder: Folder,
		rng: Random,
		rooms: { [number]: RoomData },
		boxes: { Box },
		heading: number, -- 0: -Z, 1: sola dönmüş (-X), -1: sağa dönmüş (+X)
		destroyed: boolean,
		-- Bir kapı açılınca çağrılır: (kapının açtığı oda numarası, açan oyuncu)
		onDoorOpened: ((number, Player) -> ())?,
	},
	RoomGenerator
))

local function worldBox(cf: CFrame, size: Vector3): Box
	local half = size / 2
	local r, u, b = cf.RightVector, cf.UpVector, -cf.LookVector
	local extent = Vector3.new(
		math.abs(r.X) * half.X + math.abs(u.X) * half.Y + math.abs(b.X) * half.Z,
		math.abs(r.Y) * half.X + math.abs(u.Y) * half.Y + math.abs(b.Y) * half.Z,
		math.abs(r.Z) * half.X + math.abs(u.Z) * half.Y + math.abs(b.Z) * half.Z
	)
	return { min = cf.Position - extent, max = cf.Position + extent }
end

local function boxFor(origin: CFrame, spec: Spec): Box
	return worldBox(
		origin * CFrame.new(0, spec.height / 2, -spec.length / 2),
		Vector3.new(spec.width + 1, spec.height, spec.length)
	)
end

local function insideBox(box: Box, position: Vector3): boolean
	return position.X > box.min.X
		and position.X < box.max.X
		and position.Z > box.min.Z
		and position.Z < box.max.Z
		and position.Y > box.min.Y - 2
		and position.Y < box.max.Y + 2
end

-- Yeni oda, önceki odanın çıkış duvarının hemen arkasından başlar; iki duvar üst üste binip titremesin diye.
local function nextOrigin(exitCFrame: CFrame): CFrame
	return exitCFrame * CFrame.new(0, 0, -WALL_T)
end

function RoomGenerator.new(origin: CFrame, name: string): RoomGenerator
	local folder = Instance.new("Folder")
	folder.Name = name
	folder.Parent = workspace
	return setmetatable({
		origin = origin,
		folder = folder,
		rng = Random.new(),
		rooms = {},
		boxes = {},
		heading = 0,
		destroyed = false,
		onDoorOpened = nil,
	}, RoomGenerator)
end

function RoomGenerator.overlapsRecent(self: RoomGenerator, candidate: Box): boolean
	local margin = 0.6 -- duvarı ortak olan komşu odalar çakışma sayılmaz
	for i = math.max(1, #self.boxes - RECENT + 1), #self.boxes do
		local other = self.boxes[i]
		if
			candidate.min.X < other.max.X - margin
			and candidate.max.X > other.min.X + margin
			and candidate.min.Z < other.max.Z - margin
			and candidate.max.Z > other.min.Z + margin
		then
			return true
		end
	end
	return false
end

function RoomGenerator.makeSpec(self: RoomGenerator, index: number, previousKind: string?, force: string?): Spec
	local kind = Templates.pick(index, previousKind, self.rng, force)
	local template = Templates[kind]
	local width, length = template.size(self.rng)
	return { index = index, kind = kind, width = width, length = length, height = template.height }
end

function RoomGenerator.exitOrder(self: RoomGenerator): { string }
	local roll = self.rng:NextNumber()
	if roll < 0.5 then
		return { "front", "left", "right" }
	elseif roll < 0.75 then
		return { "left", "front", "right" }
	end
	return { "right", "front", "left" }
end

-- Bu odanın çıkış yönünü ve sıradaki odayı birlikte seçer.
function RoomGenerator.planNext(self: RoomGenerator, origin: CFrame, spec: Spec): (string, Spec)
	local nextSpec = self:makeSpec(spec.index + 1, spec.kind)
	for attempt = 1, 8 do
		if attempt > 1 then
			nextSpec = self:makeSpec(spec.index + 1, spec.kind, if attempt >= 5 then "corridor" else nil)
		end
		local relax = attempt >= 7 -- son çare: geri dönmeye de izin ver
		for _, side in self:exitOrder() do
			local allowed = relax
				or side == "front"
				or (side == "left" and self.heading < 1)
				or (side == "right" and self.heading > -1)
			if allowed then
				local exit = Builder.exitCFrame(origin, spec.width, spec.length, side) :: CFrame
				if not self:overlapsRecent(boxFor(nextOrigin(exit), nextSpec)) then
					return side, nextSpec
				end
			end
		end
	end
	return "front", nextSpec
end

function RoomGenerator.lampMode(self: RoomGenerator, kind: string): string
	if kind == "boss" then
		return "red"
	elseif kind == "start" or kind == "finale" then
		return "on"
	end
	local roll = self.rng:NextNumber()
	if roll < 0.15 then
		return "off"
	elseif roll < 0.35 then
		return "flicker"
	end
	return "on"
end

function RoomGenerator.openDoor(self: RoomGenerator, panel: BasePart, prompt: ProximityPrompt, exitCFrame: CFrame, number: number, player: Player)
	if panel:GetAttribute("Open") or self.destroyed then
		return
	end
	panel:SetAttribute("Open", true)
	prompt.Enabled = false
	panel.CanCollide = false

	-- Kapı sol kenarındaki menteşe etrafında bir sonraki odaya doğru açılır.
	local hinge = exitCFrame * CFrame.new(-Config.DoorWidth / 2, Config.DoorHeight / 2, 0)
	local offset = hinge:ToObjectSpace(panel.CFrame)
	local angle = Instance.new("NumberValue")
	angle.Changed:Connect(function(value)
		if panel.Parent then
			panel.CFrame = hinge * CFrame.Angles(0, math.rad(value), 0) * offset
		end
	end)
	local tween = TweenService:Create(angle, TweenInfo.new(0.7, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Value = 100 })
	tween.Completed:Once(function()
		angle:Destroy()
	end)
	tween:Play()

	self:advance(number)
	local callback = self.onDoorOpened
	if callback then
		task.spawn(callback, number, player)
	end
end

function RoomGenerator.makeDoor(self: RoomGenerator, model: Model, exitCFrame: CFrame, number: number)
	local dw, dh = Config.DoorWidth, Config.DoorHeight
	local panel = Builder.part({
		Name = "DoorPanel",
		Size = Vector3.new(dw - 0.2, dh - 0.1, 0.4),
		CFrame = exitCFrame * CFrame.new(0, dh / 2, 0),
		Color = Color3.fromRGB(72, 56, 44),
		Material = Enum.Material.Wood,
		Parent = model,
	})
	-- Kapının üstündeki numara, odanın içinden okunur.
	local sign = Builder.part({
		Name = "DoorSign",
		Size = Vector3.new(3.2, 1.2, 0.2),
		CFrame = exitCFrame * CFrame.new(0, dh + 1, 0.7),
		Color = Color3.fromRGB(28, 28, 28),
		Parent = model,
	})
	Builder.label(sign, Enum.NormalId.Back, string.format("%03d", number))

	local prompt = Instance.new("ProximityPrompt")
	prompt.Style = Enum.ProximityPromptStyle.Custom
	prompt.ActionText = "Open"
	prompt.ObjectText = ""
	prompt.HoldDuration = 0
	prompt.MaxActivationDistance = 8
	prompt.RequiresLineOfSight = false
	prompt:SetAttribute("TextKey", "OpenDoor")
	prompt.Parent = panel
	prompt.Triggered:Connect(function(player)
		self:openDoor(panel, prompt, exitCFrame, number, player)
	end)
end

function RoomGenerator.buildRoom(self: RoomGenerator, spec: Spec, origin: CFrame)
	local box = boxFor(origin, spec)
	table.insert(self.boxes, box)

	local nextSpec: Spec? = nil
	local exitSide: string? = nil
	if spec.index < Config.RoomCount then
		exitSide, nextSpec = self:planNext(origin, spec)
		if exitSide == "left" then
			self.heading += 1
		elseif exitSide == "right" then
			self.heading -= 1
		end
	end

	local template = Templates[spec.kind]
	local room = Builder.newRoom(string.format("Room%03d", spec.index), origin, spec.width, spec.length, spec.height, template.palette)
	room:shell(spec.index > 0, exitSide)
	template.decorate(room, self.rng, exitSide)

	local mode = self:lampMode(spec.kind)
	local lampCount = math.max(1, math.floor(spec.length / 14))
	for i = 1, lampCount do
		room:lamp(Vector3.new(0, spec.height - 0.15, -spec.length * (i - 0.5) / lampCount), mode)
	end

	local exitCFrame = Builder.exitCFrame(origin, spec.width, spec.length, exitSide)
	if exitCFrame then
		self:makeDoor(room.model, exitCFrame, spec.index + 1)
	end

	room.model:SetAttribute("RoomIndex", spec.index)
	room.model:SetAttribute("Kind", spec.kind)
	room.model.Parent = self.folder
	self.rooms[spec.index] = {
		model = room.model,
		origin = origin,
		spec = spec,
		box = box,
		exitCFrame = exitCFrame,
		nextSpec = nextSpec,
	}
end

-- Silinecek odada kalan oyuncuları güvenli bir odaya taşır, sonra odayı siler.
function RoomGenerator.removeRoom(self: RoomGenerator, index: number, safeIndex: number)
	local data = self.rooms[index]
	if not data then
		return
	end
	local safe = self:spawnCFrame(safeIndex)
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
		if character and root and insideBox(data.box, root.Position) then
			character:PivotTo(safe)
		end
	end
	data.model:Destroy()
	self.rooms[index] = nil
end

-- Başlangıç odasıyla ilk odayı kurar. Doğma noktasını döndürür.
function RoomGenerator.start(self: RoomGenerator): CFrame
	self:buildRoom(self:makeSpec(0, nil), self.origin)
	local first = self.rooms[0]
	if first.nextSpec and first.exitCFrame then
		self:buildRoom(first.nextSpec, nextOrigin(first.exitCFrame))
	end
	return self:spawnCFrame(0)
end

-- `number` numaralı odanın kapısı açıldı: sıradaki odayı kur, gerideki eski odaları sil.
function RoomGenerator.advance(self: RoomGenerator, number: number)
	local current = self.rooms[number]
	if current and current.nextSpec and current.exitCFrame and not self.rooms[number + 1] then
		self:buildRoom(current.nextSpec, nextOrigin(current.exitCFrame))
	end
	for index in self.rooms do
		if index < number - Config.RoomsBehind then
			self:removeRoom(index, number - Config.RoomsBehind)
		end
	end
end

function RoomGenerator.spawnCFrame(self: RoomGenerator, index: number): CFrame
	local data = self.rooms[index]
	local origin = if data then data.origin else self.origin
	return origin * CFrame.new(0, 4, -5)
end

function RoomGenerator.destroy(self: RoomGenerator)
	self.destroyed = true
	self.folder:Destroy()
	self.rooms = {}
end

return RoomGenerator
