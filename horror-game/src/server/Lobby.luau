-- Lobi: hastane girişi, doğma noktası ve 13. kata inen asansör. Odalardan uzakta (+Z tarafında) durur.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))
local Builder = require(script.Parent:WaitForChild("Builder"))

local ORIGIN = CFrame.new(0, 0, 260)
local HALL_W, HALL_L, HALL_H = 36, 36, 14
local CAB_W, CAB_L, CAB_H = 12, 12, 11

local Lobby = {}

local zoneCFrame = CFrame.new()
local zoneSize = Vector3.new(CAB_W - 1.5, 10, CAB_L - 1.5)
local boardLabel: TextLabel? = nil
local doors: { { part: BasePart, closed: CFrame, open: CFrame } } = {}

local function rgb(r: number, g: number, b: number): Color3
	return Color3.fromRGB(r, g, b)
end

function Lobby.build()
	local folder = Instance.new("Folder")
	folder.Name = "Lobby"

	-- Giriş salonu
	local hall = Builder.newRoom("Hall", ORIGIN, HALL_W, HALL_L, HALL_H, {
		wall = rgb(176, 170, 152),
		wallMaterial = Enum.Material.SmoothPlastic,
		floor = rgb(96, 90, 80),
		floorMaterial = Enum.Material.Marble,
		ceiling = rgb(150, 146, 138),
		prop = rgb(80, 85, 90),
	})
	hall:shell(false, "front")
	for _, z in { -9, -27 } do
		for _, x in { -9, 9 } do
			hall:lamp(Vector3.new(x, HALL_H - 0.15, z), "on")
		end
	end
	-- Danışma masası ve bekleme sandalyeleri
	hall:add(Vector3.new(10, 3.5, 3), CFrame.new(-11, 1.75, -26), { Color = rgb(110, 85, 65), Material = Enum.Material.Wood })
	for row = 0, 1 do
		for i = 0, 3 do
			hall:add(Vector3.new(2, 1.6, 2), CFrame.new(8 + i * 2.4, 0.8, -14 - row * 5), { Color = rgb(60, 90, 110) })
			hall:add(Vector3.new(2, 2, 0.4), CFrame.new(8 + i * 2.4, 2.4, -13.2 - row * 5), { Color = rgb(60, 90, 110) })
		end
	end
	-- Arka duvarda oyunun adı
	local title = hall:add(Vector3.new(16, 4, 0.2), CFrame.new(0, 9, -0.7), { Color = rgb(30, 30, 30) })
	Builder.label(title, Enum.NormalId.Front, Config.GameName:upper(), rgb(200, 40, 30))
	hall.model.Parent = folder

	-- Doğma noktası
	local spawn = Instance.new("SpawnLocation")
	spawn.Name = "LobbySpawn"
	spawn.Anchored = true
	spawn.Neutral = true
	spawn.Duration = 0
	spawn.Size = Vector3.new(8, 1, 8)
	spawn.CFrame = ORIGIN * CFrame.new(0, 0.5, -8)
	spawn.Color = rgb(90, 30, 30)
	spawn.Material = Enum.Material.Fabric
	spawn.TopSurface = Enum.SurfaceType.Smooth
	spawn.Parent = folder

	-- Asansör kabini: salonun ön duvarındaki boşluğun arkasında
	local exitCFrame = Builder.exitCFrame(ORIGIN, HALL_W, HALL_L, "front") :: CFrame
	local cab = Builder.newRoom("Elevator", exitCFrame, CAB_W, CAB_L, CAB_H, {
		wall = rgb(130, 132, 136),
		wallMaterial = Enum.Material.DiamondPlate,
		floor = rgb(70, 70, 72),
		floorMaterial = Enum.Material.DiamondPlate,
		ceiling = rgb(100, 100, 104),
		prop = rgb(140, 140, 145),
	})
	cab:shell(true, nil)
	cab:lamp(Vector3.new(0, CAB_H - 0.15, -CAB_L / 2), "flicker")
	cab.model.Parent = folder

	-- Sürgülü asansör kapıları
	local dw, dh = Config.DoorWidth, Config.DoorHeight
	for _, sx in { -1, 1 } do
		local closed = exitCFrame * CFrame.new(sx * dw / 4, dh / 2, -0.8)
		local open = exitCFrame * CFrame.new(sx * (dw * 0.75 - 0.2), dh / 2, -0.8)
		local part = Builder.part({
			Name = "ElevatorDoor",
			Size = Vector3.new(dw / 2, dh, 0.4),
			CFrame = open,
			Color = rgb(150, 152, 158),
			Material = Enum.Material.Metal,
			Parent = cab.model,
		})
		table.insert(doors, { part = part, closed = closed, open = open })
	end

	-- Kapının üstündeki tabela: geri sayım ve durum
	local board = Builder.part({
		Name = "Board",
		Size = Vector3.new(12, 3.6, 0.2),
		CFrame = exitCFrame * CFrame.new(0, dh + 2.4, 0.7),
		Color = rgb(20, 20, 20),
		Parent = folder,
	})
	boardLabel = Builder.label(board, Enum.NormalId.Back, "", rgb(230, 60, 45), Enum.Font.Code)

	zoneCFrame = exitCFrame * CFrame.new(0, 5, -CAB_L / 2)
	folder.Parent = workspace
end

function Lobby.setBoard(text: string)
	if boardLabel then
		boardLabel.Text = text
	end
end

function Lobby.setDoors(open: boolean)
	for _, door in doors do
		TweenService:Create(door.part, TweenInfo.new(1.2, Enum.EasingStyle.Sine), {
			CFrame = if open then door.open else door.closed,
		}):Play()
	end
end

-- Asansörün içinde duran, oyunda olmayan ve canlı oyuncular.
function Lobby.playersInElevator(): { Player }
	local list = {}
	for _, player in Players:GetPlayers() do
		local character = player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if root and humanoid and humanoid.Health > 0 and not player:GetAttribute("InGame") then
			local rel = zoneCFrame:PointToObjectSpace(root.Position)
			if math.abs(rel.X) < zoneSize.X / 2 and math.abs(rel.Y) < zoneSize.Y / 2 and math.abs(rel.Z) < zoneSize.Z / 2 then
				table.insert(list, player)
			end
		end
	end
	return list
end

return Lobby
