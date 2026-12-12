-- Lobi: hastane giriş salonu ve doğma noktası. Odalardan ve oyun haritalarından uzakta (+Z tarafında) durur.
-- Oyun menüden başlatılır; ön duvardaki asansör sadece süs.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))
local Builder = require(script.Parent:WaitForChild("Builder"))

local ORIGIN = CFrame.new(0, 0, 260)
local HALL_W, HALL_L, HALL_H = 36, 36, 14

local Lobby = {}

local function rgb(r: number, g: number, b: number): Color3
	return Color3.fromRGB(r, g, b)
end

function Lobby.build()
	local folder = Instance.new("Folder")
	folder.Name = "Lobby"

	local hall = Builder.newRoom("Hall", ORIGIN, HALL_W, HALL_L, HALL_H, {
		wall = rgb(176, 170, 152),
		wallMaterial = Enum.Material.SmoothPlastic,
		floor = rgb(96, 90, 80),
		floorMaterial = Enum.Material.Marble,
		ceiling = rgb(150, 146, 138),
		prop = rgb(80, 85, 90),
	})
	hall:shell(false, nil)
	for _, z in { -9, -27 } do
		for _, x in { -9, 9 } do
			hall:lamp(Vector3.new(x, HALL_H - 0.15, z), if z == -27 and x == 9 then "flicker" else "on")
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

	-- Ön duvarda kapalı asansör kapıları (süs)
	local dw, dh = Config.DoorWidth, Config.DoorHeight
	for _, sx in { -1, 1 } do
		hall:add(Vector3.new(dw / 2 - 0.1, dh, 0.3), CFrame.new(sx * dw / 4, dh / 2, -HALL_L + 0.65), {
			Color = rgb(140, 142, 148),
			Material = Enum.Material.Metal,
		})
	end
	hall:add(Vector3.new(dw + 1.2, 0.6, 0.4), CFrame.new(0, dh + 0.3, -HALL_L + 0.7), { Color = rgb(90, 90, 92), Material = Enum.Material.Metal })
	local plate = hall:add(Vector3.new(2.4, 1.6, 0.2), CFrame.new(0, dh + 1.8, -HALL_L + 0.6), { Color = rgb(25, 25, 25) })
	Builder.label(plate, Enum.NormalId.Back, "13", rgb(200, 40, 30))
	hall.model.Parent = folder

	local spawn = Instance.new("SpawnLocation")
	spawn.Name = "LobbySpawn"
	spawn.Anchored = true
	spawn.Neutral = true
	spawn.Duration = 0
	spawn.Size = Vector3.new(8, 1, 8)
	spawn.CFrame = ORIGIN * CFrame.new(0, 0.5, -10)
	spawn.Color = rgb(90, 30, 30)
	spawn.Material = Enum.Material.Fabric
	spawn.TopSurface = Enum.SurfaceType.Smooth
	spawn.Parent = folder

	folder.Parent = workspace
end

return Lobby
