-- Oda türleri: boyut, renk paleti ve eşyalar. Eşyalar şimdilik düz bloklar, sonra Blender modelleriyle değişecek.
-- decorate(room, rng, exitSide) çıkış kapısının önünü kapatmamalı: yan çıkış varsa o duvarın uzak ucuna yakın durur
-- (Builder.sideDoorDepth), oraya eşya konmaz.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))
local Builder = require(script.Parent:WaitForChild("Builder"))

type Room = Builder.Room

local function rgb(r: number, g: number, b: number): Color3
	return Color3.fromRGB(r, g, b)
end

-- sx = -1 sol duvar, 1 sağ duvar. z'de duran ve z boyunca halfLength yarı boyu olan eşya, o duvardaki çıkış
-- kapısının önüne denk geliyorsa true.
local function nearDoor(room: Room, exitSide: string?, sx: number, z: number, halfLength: number): boolean
	if exitSide ~= (if sx < 0 then "left" else "right") then
		return false
	end
	local doorZ = -Builder.sideDoorDepth(room.length)
	return math.abs(z - doorZ) < Config.DoorWidth / 2 + halfLength + 1.5
end

local function box(room: Room, size: Vector3, cf: CFrame, color: Color3, material: Enum.Material?): Part
	return room:add(size, cf, { Color = color, Material = material or Enum.Material.SmoothPlastic })
end

local function bed(room: Room, cf: CFrame)
	box(room, Vector3.new(3.6, 1, 7), cf * CFrame.new(0, 1.4, 0), rgb(150, 150, 145), Enum.Material.Metal)
	box(room, Vector3.new(3.3, 0.6, 6.8), cf * CFrame.new(0, 2.2, 0), rgb(205, 200, 185), Enum.Material.Fabric)
	box(room, Vector3.new(2.4, 0.4, 1.2), cf * CFrame.new(0, 2.7, -2.7), rgb(225, 222, 210), Enum.Material.Fabric)
	for _, x in { -1.6, 1.6 } do
		for _, z in { -3.2, 3.2 } do
			box(room, Vector3.new(0.3, 1, 0.3), cf * CFrame.new(x, 0.5, z), rgb(110, 110, 110), Enum.Material.Metal)
		end
	end
end

local function ivStand(room: Room, cf: CFrame)
	box(room, Vector3.new(0.25, 6, 0.25), cf * CFrame.new(0, 3, 0), rgb(160, 160, 165), Enum.Material.Metal)
	box(room, Vector3.new(1.6, 0.2, 1.6), cf * CFrame.new(0, 0.1, 0), rgb(120, 120, 125), Enum.Material.Metal)
	box(room, Vector3.new(0.8, 1.1, 0.3), cf * CFrame.new(0, 5.4, 0.3), rgb(190, 210, 200), Enum.Material.Glass)
end

local Templates = {}

Templates.start = {
	height = 12,
	palette = {
		wall = rgb(150, 150, 140),
		wallMaterial = Enum.Material.SmoothPlastic,
		floor = rgb(80, 78, 72),
		floorMaterial = Enum.Material.Concrete,
		ceiling = rgb(120, 120, 115),
		prop = rgb(110, 110, 110),
	},
	size = function(_rng: Random)
		return 16, 18
	end,
	decorate = function(room: Room, _rng: Random, _exitSide: string?)
		-- Arka duvarda kapalı asansör kapıları: oyuncular buradan iner.
		for _, x in { -1.6, 1.6 } do
			box(room, Vector3.new(3.1, 9, 0.3), CFrame.new(x, 4.5, -0.65), rgb(135, 138, 142), Enum.Material.Metal)
		end
		box(room, Vector3.new(7.6, 0.6, 0.4), CFrame.new(0, 9.3, -0.7), rgb(90, 90, 92), Enum.Material.Metal)
		local plate = box(room, Vector3.new(2.4, 1.6, 0.2), CFrame.new(0, 10.6, -0.6), rgb(25, 25, 25))
		Builder.label(plate, Enum.NormalId.Front, "13", rgb(200, 40, 30))
		-- Bekleme bankı
		box(room, Vector3.new(1.6, 1.6, 6), CFrame.new(-room.width / 2 + 1.3, 0.8, -room.length * 0.3), rgb(70, 75, 80))
	end,
}

Templates.corridor = {
	height = 12,
	palette = {
		wall = rgb(160, 176, 158),
		wallMaterial = Enum.Material.SmoothPlastic,
		floor = rgb(88, 92, 86),
		floorMaterial = Enum.Material.Marble,
		ceiling = rgb(140, 140, 135),
		prop = rgb(90, 95, 92),
	},
	size = function(rng: Random)
		return 10, rng:NextInteger(40, 64)
	end,
	decorate = function(room: Room, rng: Random, exitSide: string?)
		local w, l = room.width, room.length
		for _, sx in { -1, 1 } do
			-- Sahte kapılar (açılmayan hasta odası kapıları)
			for _ = 1, rng:NextInteger(1, 3) do
				local z = -rng:NextNumber(6, l - 6)
				if not nearDoor(room, exitSide, sx, z, 2.5) then
					box(room, Vector3.new(0.3, 8, 5), CFrame.new(sx * (w / 2 - 0.65), 4, z), rgb(70, 58, 48), Enum.Material.Wood)
					local plate = box(room, Vector3.new(0.2, 0.8, 1.6), CFrame.new(sx * (w / 2 - 0.85), 8.6, z), rgb(30, 30, 30))
					Builder.label(plate, if sx < 0 then Enum.NormalId.Right else Enum.NormalId.Left, `13-{rng:NextInteger(1, 40)}`)
				end
			end
			-- Bank
			if rng:NextNumber() < 0.6 then
				local z = -rng:NextNumber(5, l - 5)
				if not nearDoor(room, exitSide, sx, z, 2.25) then
					box(room, Vector3.new(1.4, 1.5, 4.5), CFrame.new(sx * (w / 2 - 1.2), 0.75, z), rgb(60, 66, 72))
				end
			end
		end
		-- Kenarda unutulmuş sedye
		if rng:NextNumber() < 0.5 then
			local sx = if rng:NextNumber() < 0.5 then -1 else 1
			local z = -rng:NextNumber(8, l - 8)
			if not nearDoor(room, exitSide, sx, z, 3.6) then
				bed(room, CFrame.new(sx * (w / 2 - 2.3), 0, z))
			end
		end
	end,
}

Templates.patient = {
	height = 12,
	palette = {
		wall = rgb(182, 175, 158),
		wallMaterial = Enum.Material.SmoothPlastic,
		floor = rgb(108, 102, 92),
		floorMaterial = Enum.Material.WoodPlanks,
		ceiling = rgb(150, 148, 140),
		prop = rgb(120, 120, 115),
	},
	size = function(rng: Random)
		return rng:NextInteger(24, 30), rng:NextInteger(24, 30)
	end,
	decorate = function(room: Room, rng: Random, exitSide: string?)
		local w, l = room.width, room.length
		for _, sx in { -1, 1 } do
			for _, fz in { 0.25, 0.75 } do
				if not nearDoor(room, exitSide, sx, -l * fz, 2) then
					local cf = CFrame.new(sx * (w / 2 - 4), 0, -l * fz) * CFrame.Angles(0, math.rad(if sx < 0 then 90 else -90), 0)
					bed(room, cf)
					if rng:NextNumber() < 0.5 then
						ivStand(room, CFrame.new(sx * (w / 2 - 1.5), 0, -l * fz + 3))
					end
				end
			end
			-- Yataklar arası perde
			if not nearDoor(room, exitSide, sx, -l / 2, 0.1) then
				room:add(Vector3.new(7, 9, 0.2), CFrame.new(sx * (w / 2 - 4), 4.8, -l / 2), {
					Color = rgb(150, 175, 170),
					Material = Enum.Material.Fabric,
					Transparency = 0.15,
				})
			end
		end
	end,
}

Templates.morgue = {
	height = 12,
	palette = {
		wall = rgb(150, 165, 170),
		wallMaterial = Enum.Material.SmoothPlastic,
		floor = rgb(78, 88, 92),
		floorMaterial = Enum.Material.Slate,
		ceiling = rgb(120, 128, 130),
		prop = rgb(150, 155, 160),
	},
	size = function(rng: Random)
		return rng:NextInteger(22, 26), rng:NextInteger(28, 34)
	end,
	decorate = function(room: Room, rng: Random, exitSide: string?)
		local w, l = room.width, room.length
		-- Morg dolapları: yan duvarlarda, ortası boş kalır
		for _, sx in { -1, 1 } do
			for _, range in { { 0.12, 0.38 }, { 0.62, 0.88 } } do
				local z0, z1 = -l * range[1], -l * range[2]
				local count = math.floor(math.abs(z1 - z0) / 2.9)
				for c = 0, count - 1 do
					local z = z0 - 1.45 - c * 2.9
					for row = 0, (if nearDoor(room, exitSide, sx, z, 1.35) then -1 else 2) do
						local front = box(room, Vector3.new(0.3, 2.3, 2.7), CFrame.new(sx * (w / 2 - 0.65), 1.4 + row * 2.6, z), rgb(150, 155, 160), Enum.Material.Metal)
						front.Name = "Drawer"
						box(room, Vector3.new(0.3, 0.25, 1.2), CFrame.new(sx * (w / 2 - 0.95), 1.4 + row * 2.6, z), rgb(90, 90, 95), Enum.Material.Metal)
					end
				end
			end
		end
		-- Otopsi masaları ve çarşaf altındaki şekiller
		for _, x in { -4.5, 4.5 } do
			local z = -l * (0.35 + rng:NextNumber() * 0.3)
			box(room, Vector3.new(3, 0.4, 7.5), CFrame.new(x, 3, z), rgb(165, 170, 175), Enum.Material.Metal)
			box(room, Vector3.new(0.6, 3, 0.6), CFrame.new(x, 1.5, z), rgb(110, 112, 115), Enum.Material.Metal)
			if rng:NextNumber() < 0.7 then
				box(room, Vector3.new(2.2, 0.9, 6), CFrame.new(x, 3.6, z), rgb(215, 215, 208), Enum.Material.Fabric)
			end
		end
	end,
}

Templates.lab = {
	height = 12,
	palette = {
		wall = rgb(198, 202, 202),
		wallMaterial = Enum.Material.SmoothPlastic,
		floor = rgb(115, 120, 120),
		floorMaterial = Enum.Material.Marble,
		ceiling = rgb(160, 162, 162),
		prop = rgb(90, 95, 100),
	},
	size = function(rng: Random)
		return rng:NextInteger(24, 28), rng:NextInteger(26, 32)
	end,
	decorate = function(room: Room, rng: Random, exitSide: string?)
		local w, l = room.width, room.length
		for _, sx in { -1, 1 } do
			for _, fz in { 0.25, 0.75 } do
				local x, z = sx * (w / 2 - 2), -l * fz
				if nearDoor(room, exitSide, sx, z, 4) then
					continue
				end
				box(room, Vector3.new(3, 3.2, 8), CFrame.new(x, 1.6, z), rgb(75, 80, 88))
				box(room, Vector3.new(3.2, 0.2, 8.2), CFrame.new(x, 3.3, z), rgb(30, 30, 32))
				-- Deney tüpleri
				for i = 1, rng:NextInteger(2, 5) do
					local tube = room:add(Vector3.new(1.2, 0.5, 0.5), CFrame.new(x, 4, z - 3 + i * 1.2), {
						Color = if rng:NextNumber() < 0.5 then rgb(80, 220, 120) else rgb(90, 160, 230),
						Material = Enum.Material.Neon,
						Transparency = 0.3,
						Shape = Enum.PartType.Cylinder,
						CastShadow = false,
					})
					tube.CFrame = tube.CFrame * CFrame.Angles(0, 0, math.rad(90))
				end
			end
		end
		-- Köşelerde kafesler
		for _, sx in { -1, 1 } do
			if rng:NextNumber() < 0.7 and not nearDoor(room, exitSide, sx, -l + 3, 2) then
				room:add(Vector3.new(4, 4, 4), CFrame.new(sx * (w / 2 - 3), 2, -l + 3), {
					Color = rgb(120, 120, 120),
					Material = Enum.Material.ForceField,
				})
			end
		end
		-- Ortada çalışma masası (yan çıkış varsa da yol kalır)
		box(room, Vector3.new(5, 3.2, 3), CFrame.new(0, 1.6, -l / 2), rgb(75, 80, 88))
	end,
}

Templates.boiler = {
	height = 12,
	palette = {
		wall = rgb(92, 86, 80),
		wallMaterial = Enum.Material.Concrete,
		floor = rgb(60, 58, 55),
		floorMaterial = Enum.Material.Concrete,
		ceiling = rgb(70, 68, 65),
		prop = rgb(80, 75, 70),
	},
	size = function(rng: Random)
		return rng:NextInteger(24, 28), rng:NextInteger(30, 36)
	end,
	decorate = function(room: Room, rng: Random, exitSide: string?)
		local w, l, h = room.width, room.length, room.height
		-- Tavan boruları
		for _, x in { -w / 2 + 2, -w / 2 + 3.8, w / 2 - 2 } do
			local pipe = room:add(Vector3.new(l, 1.3, 1.3), CFrame.new(x, h - 1.6, -l / 2) * CFrame.Angles(0, math.rad(90), 0), {
				Color = rgb(110, 85, 60),
				Material = Enum.Material.CorrodedMetal,
				Shape = Enum.PartType.Cylinder,
			})
			pipe.Name = "Pipe"
		end
		-- Kazan
		for _, sx in { -1, 1 } do
			if not nearDoor(room, exitSide, sx, -l * 0.25, 3) then
				local tank = room:add(Vector3.new(9, 6, 6), CFrame.new(sx * (w / 2 - 4), 4.5, -l * 0.25) * CFrame.Angles(0, 0, math.rad(90)), {
					Color = rgb(95, 70, 55),
					Material = Enum.Material.CorrodedMetal,
					Shape = Enum.PartType.Cylinder,
				})
				tank.Name = "Boiler"
				break
			end
		end
		-- Su birikintileri
		for _ = 1, rng:NextInteger(2, 4) do
			room:add(Vector3.new(rng:NextNumber(2, 5), 0.05, rng:NextNumber(2, 4)), CFrame.new(rng:NextNumber(-w / 3, w / 3), 0.03, -rng:NextNumber(4, l - 4)), {
				Color = rgb(30, 34, 36),
				Material = Enum.Material.Glass,
				Reflectance = 0.35,
				Transparency = 0.2,
				CanCollide = false,
				CastShadow = false,
			})
		end
	end,
}

Templates.boss = {
	height = 18,
	palette = {
		wall = rgb(70, 60, 60),
		wallMaterial = Enum.Material.Concrete,
		floor = rgb(42, 36, 36),
		floorMaterial = Enum.Material.Concrete,
		ceiling = rgb(50, 45, 45),
		prop = rgb(60, 55, 55),
	},
	size = function(_rng: Random)
		return 40, 60
	end,
	decorate = function(room: Room, _rng: Random, _exitSide: string?)
		local w, l, h = room.width, room.length, room.height
		for _, x in { -w / 4, w / 4 } do
			for _, fz in { 0.3, 0.7 } do
				box(room, Vector3.new(3, h, 3), CFrame.new(x, h / 2, -l * fz), rgb(80, 72, 70), Enum.Material.Concrete)
			end
		end
	end,
}

Templates.finale = {
	height = 14,
	palette = {
		wall = rgb(120, 95, 75),
		wallMaterial = Enum.Material.WoodPlanks,
		floor = rgb(70, 50, 40),
		floorMaterial = Enum.Material.Wood,
		ceiling = rgb(90, 80, 70),
		prop = rgb(80, 60, 45),
	},
	size = function(_rng: Random)
		return 30, 30
	end,
	decorate = function(room: Room, rng: Random, _exitSide: string?)
		local w, l = room.width, room.length
		-- Baş doktorun masası
		box(room, Vector3.new(9, 3.2, 4), CFrame.new(0, 1.6, -l + 6), rgb(75, 50, 35), Enum.Material.Wood)
		box(room, Vector3.new(3, 4, 3), CFrame.new(0, 2, -l + 3), rgb(40, 30, 25), Enum.Material.Leather)
		for _ = 1, 8 do
			room:add(Vector3.new(1.2, 0.05, 1.6), CFrame.new(rng:NextNumber(-4, 4), 3.25, -l + 6 + rng:NextNumber(-1.5, 1.5)) * CFrame.Angles(0, rng:NextNumber(0, math.pi), 0), {
				Color = rgb(225, 220, 200),
				Material = Enum.Material.Fabric,
				CastShadow = false,
			})
		end
		-- Dosya dolapları
		for _, sx in { -1, 1 } do
			for i = 0, 2 do
				box(room, Vector3.new(2.5, 6, 3), CFrame.new(sx * (w / 2 - 1.8), 3, -l + 4 + i * 3.2), rgb(85, 90, 95), Enum.Material.Metal)
			end
		end
	end,
}

local POOL = { "corridor", "corridor", "patient", "morgue", "lab", "boiler" }

-- Odanın türünü seçer: 0 başlangıç, son oda finale, her BossEvery'de boss, arası rastgele (aynısı üst üste gelmez).
-- force verilirse normal odalarda o tür seçilir (yer kalmadığında dar koridor denemek için).
function Templates.pick(index: number, lastKind: string?, rng: Random, force: string?): string
	if index == 0 then
		return "start"
	elseif index >= Config.RoomCount then
		return "finale"
	elseif index % Config.BossEvery == 0 then
		return "boss"
	elseif force then
		return force
	end
	local kind
	repeat
		kind = POOL[rng:NextInteger(1, #POOL)]
	until kind ~= lastKind
	return kind
end

return Templates
