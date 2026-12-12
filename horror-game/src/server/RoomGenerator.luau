-- Rastgele oda dizisi. Her oda bir öncekinin çıkış kapısına eklenir; çıkış önde, solda ya da sağda olabilir.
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

local RoomGenerator = {}

RoomGenerator.Origin = CFrame.new(0, 0, 0)
-- Bir kapı açılınca çağrılır: (kapının açtığı oda numarası, açan oyuncu)
RoomGenerator.onDoorOpened = nil :: ((number, Player) -> ())?

local rng = Random.new()
local folder: Folder? = nil
local rooms: { [number]: RoomData } = {}
local boxes: { Box } = {}
local heading = 0 -- 0: -Z, 1: sola dönmüş (-X), -1: sağa dönmüş (+X)
local RECENT = Config.RoomsBehind + 3 -- çakışma kontrolünde bakılan son oda sayısı (eskiler zaten silinir)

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

local function overlapsRecent(candidate: Box): boolean
	local margin = 0.6 -- duvarı ortak olan komşu odalar çakışma sayılmaz
	for i = math.max(1, #boxes - RECENT + 1), #boxes do
		local other = boxes[i]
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

local function makeSpec(index: number, previousKind: string?, force: string?): Spec
	local kind = Templates.pick(index, previousKind, rng, force)
	local template = Templates[kind]
	local width, length = template.size(rng)
	return { index = index, kind = kind, width = width, length = length, height = template.height }
end

local function exitOrder(): { string }
	local roll = rng:NextNumber()
	if roll < 0.5 then
		return { "front", "left", "right" }
	elseif roll < 0.75 then
		return { "left", "front", "right" }
	end
	return { "right", "front", "left" }
end

-- Bu odanın çıkış yönünü ve sıradaki odayı birlikte seçer.
local function planNext(origin: CFrame, spec: Spec): (string, Spec)
	local nextSpec = makeSpec(spec.index + 1, spec.kind)
	for attempt = 1, 8 do
		if attempt > 1 then
			nextSpec = makeSpec(spec.index + 1, spec.kind, if attempt >= 5 then "corridor" else nil)
		end
		local relax = attempt >= 7 -- son çare: geri dönmeye de izin ver
		for _, side in exitOrder() do
			local allowed = relax or side == "front" or (side == "left" and heading < 1) or (side == "right" and heading > -1)
			if allowed then
				local exit = Builder.exitCFrame(origin, spec.width, spec.length, side) :: CFrame
				if not overlapsRecent(boxFor(exit, nextSpec)) then
					return side, nextSpec
				end
			end
		end
	end
	return "front", nextSpec
end

local function lampMode(kind: string): string
	if kind == "boss" then
		return "red"
	elseif kind == "start" or kind == "finale" then
		return "on"
	end
	local roll = rng:NextNumber()
	if roll < 0.15 then
		return "off"
	elseif roll < 0.35 then
		return "flicker"
	end
	return "on"
end

local function openDoor(panel: BasePart, prompt: ProximityPrompt, exitCFrame: CFrame, number: number, player: Player)
	if panel:GetAttribute("Open") then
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
		panel.CFrame = hinge * CFrame.Angles(0, math.rad(value), 0) * offset
	end)
	local tween = TweenService:Create(angle, TweenInfo.new(0.7, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Value = 100 })
	tween.Completed:Once(function()
		angle:Destroy()
	end)
	tween:Play()

	RoomGenerator.advance(number)
	local callback = RoomGenerator.onDoorOpened
	if callback then
		task.spawn(callback, number, player)
	end
end

local function makeDoor(model: Model, exitCFrame: CFrame, number: number)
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
	prompt.ActionText = "Open"
	prompt.ObjectText = ""
	prompt.HoldDuration = 0
	prompt.MaxActivationDistance = 8
	prompt.RequiresLineOfSight = false
	prompt:SetAttribute("TextKey", "OpenDoor")
	prompt.Parent = panel
	prompt.Triggered:Connect(function(player)
		openDoor(panel, prompt, exitCFrame, number, player)
	end)
end

local function buildRoom(spec: Spec, origin: CFrame)
	local box = boxFor(origin, spec)
	table.insert(boxes, box)

	local nextSpec: Spec? = nil
	local exitSide: string? = nil
	if spec.index < Config.RoomCount then
		exitSide, nextSpec = planNext(origin, spec)
		if exitSide == "left" then
			heading += 1
		elseif exitSide == "right" then
			heading -= 1
		end
	end

	local template = Templates[spec.kind]
	local room = Builder.newRoom(string.format("Room%03d", spec.index), origin, spec.width, spec.length, spec.height, template.palette)
	room:shell(spec.index > 0, exitSide)
	template.decorate(room, rng, exitSide)

	local mode = lampMode(spec.kind)
	local lampCount = math.max(1, math.floor(spec.length / 14))
	for i = 1, lampCount do
		room:lamp(Vector3.new(0, spec.height - 0.15, -spec.length * (i - 0.5) / lampCount), mode)
	end

	local exitCFrame = Builder.exitCFrame(origin, spec.width, spec.length, exitSide)
	if exitCFrame then
		makeDoor(room.model, exitCFrame, spec.index + 1)
	end

	room.model:SetAttribute("RoomIndex", spec.index)
	room.model:SetAttribute("Kind", spec.kind)
	room.model.Parent = folder
	rooms[spec.index] = {
		model = room.model,
		origin = origin,
		spec = spec,
		box = box,
		exitCFrame = exitCFrame,
		nextSpec = nextSpec,
	}
end

local function insideBox(box: Box, position: Vector3): boolean
	return position.X > box.min.X
		and position.X < box.max.X
		and position.Z > box.min.Z
		and position.Z < box.max.Z
		and position.Y > box.min.Y - 2
		and position.Y < box.max.Y + 2
end

-- Silinecek odada kalan oyuncuları güvenli bir odaya taşır, sonra odayı siler.
local function removeRoom(index: number, safeIndex: number)
	local data = rooms[index]
	if not data then
		return
	end
	local safe = RoomGenerator.spawnCFrame(safeIndex)
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
		if character and root and insideBox(data.box, root.Position) then
			character:PivotTo(safe)
		end
	end
	data.model:Destroy()
	rooms[index] = nil
end

function RoomGenerator.clear()
	if folder then
		folder:Destroy()
	end
	local newFolder = Instance.new("Folder")
	newFolder.Name = "Rooms"
	newFolder.Parent = workspace
	folder = newFolder
	rooms = {}
	boxes = {}
	heading = 0
end

-- Yeni bir oyun için odaları sıfırlar; başlangıç odasıyla ilk odayı kurar. Doğma noktasını döndürür.
function RoomGenerator.start(): CFrame
	RoomGenerator.clear()
	buildRoom(makeSpec(0, nil), RoomGenerator.Origin)
	local first = rooms[0]
	if first.nextSpec and first.exitCFrame then
		buildRoom(first.nextSpec, first.exitCFrame)
	end
	return RoomGenerator.spawnCFrame(0)
end

-- `number` numaralı odanın kapısı açıldı: sıradaki odayı kur, gerideki eski odaları sil.
function RoomGenerator.advance(number: number)
	local current = rooms[number]
	if current and current.nextSpec and current.exitCFrame and not rooms[number + 1] then
		buildRoom(current.nextSpec, current.exitCFrame)
	end
	for index in rooms do
		if index < number - Config.RoomsBehind then
			removeRoom(index, number - Config.RoomsBehind)
		end
	end
end

function RoomGenerator.spawnCFrame(index: number): CFrame
	local data = rooms[index]
	if not data then
		return RoomGenerator.Origin * CFrame.new(0, 4, -5)
	end
	return data.origin * CFrame.new(0, 4, -5)
end

return RoomGenerator
