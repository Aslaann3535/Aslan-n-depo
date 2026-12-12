-- Kanat temaları ve eşyalar. Eşyalar şimdilik düz bloklar, sonra modellerle değişecek.
-- Her eşya bir duvara dayanır: build(add, cf) çağrılırken cf zemindeki duvar yüzündedir, LookVector odanın içine bakar.
-- w: duvar boyunca genişlik, d: odaya doğru derinlik. container = true olan eşyalar aranabilir (dolap, çekmece...).
-- hide = true olan eşyaların içine saklanılır (dolap/locker).
local Decor = {}

export type AddFn = (size: Vector3, cframe: CFrame, color: Color3, material: Enum.Material?, name: string?) -> Part

export type Prop = {
	w: number,
	d: number,
	container: boolean?,
	hide: boolean?,
	build: (add: AddFn, cf: CFrame, rng: Random) -> Part?,
}

export type Theme = {
	nameKey: string,
	wall: Color3,
	wallMaterial: Enum.Material,
	ceiling: Color3,
	corridorFloor: Color3,
	corridorFloorMaterial: Enum.Material,
	roomFloor: Color3,
	roomFloorMaterial: Enum.Material,
	door: Color3,
	doorMaterial: Enum.Material,
	props: { string },
	center: { string },
	corridorProps: { string },
	pipes: boolean?,
}

local function rgb(r: number, g: number, b: number): Color3
	return Color3.fromRGB(r, g, b)
end

local M = Enum.Material

local Props: { [string]: Prop } = {}

Props.bed = {
	w = 3.8,
	d = 7.4,
	build = function(add, cf)
		add(Vector3.new(3.6, 1, 7), cf * CFrame.new(0, 1.4, -3.7), rgb(150, 150, 145), M.Metal)
		add(Vector3.new(3.3, 0.6, 6.8), cf * CFrame.new(0, 2.2, -3.7), rgb(205, 200, 185), M.Fabric)
		add(Vector3.new(2.4, 0.4, 1.2), cf * CFrame.new(0, 2.7, -1), rgb(225, 222, 210), M.Fabric)
		for _, x in { -1.6, 1.6 } do
			for _, z in { -0.5, -6.9 } do
				add(Vector3.new(0.3, 1, 0.3), cf * CFrame.new(x, 0.5, z), rgb(110, 110, 110), M.Metal)
			end
		end
		return nil
	end,
}

Props.nightstand = {
	w = 2.2,
	d = 2.2,
	container = true,
	build = function(add, cf)
		local body = add(Vector3.new(2, 2.4, 2), cf * CFrame.new(0, 1.2, -1.05), rgb(150, 135, 110), M.Wood, "Nightstand")
		add(Vector3.new(1.6, 0.08, 0.1), cf * CFrame.new(0, 1.7, -2.08), rgb(60, 50, 40), M.Wood)
		return body
	end,
}

Props.cabinet = {
	w = 3.2,
	d = 1.8,
	container = true,
	build = function(add, cf)
		local body = add(Vector3.new(3, 7, 1.6), cf * CFrame.new(0, 3.5, -0.85), rgb(120, 128, 125), M.Metal, "Cabinet")
		add(Vector3.new(0.08, 6.6, 0.1), cf * CFrame.new(0, 3.5, -1.68), rgb(50, 52, 52), M.Metal)
		add(Vector3.new(0.15, 0.8, 0.15), cf * CFrame.new(0.35, 3.6, -1.72), rgb(180, 180, 175), M.Metal)
		return body
	end,
}

Props.locker = {
	w = 2.4,
	d = 1.8,
	hide = true,
	build = function(add, cf)
		local body = add(Vector3.new(2.2, 7.4, 1.6), cf * CFrame.new(0, 3.7, -0.85), rgb(95, 110, 120), M.Metal, "Locker")
		for i = 0, 2 do
			add(Vector3.new(1.4, 0.08, 0.1), cf * CFrame.new(0, 6.4 - i * 0.3, -1.68), rgb(40, 45, 50), M.Metal)
		end
		return body
	end,
}

Props.ivStand = {
	w = 1.8,
	d = 1.8,
	build = function(add, cf)
		add(Vector3.new(0.25, 6, 0.25), cf * CFrame.new(0, 3, -0.9), rgb(160, 160, 165), M.Metal)
		add(Vector3.new(1.6, 0.2, 1.6), cf * CFrame.new(0, 0.1, -0.9), rgb(120, 120, 125), M.Metal)
		add(Vector3.new(0.8, 1.1, 0.3), cf * CFrame.new(0, 5.4, -1.2), rgb(190, 210, 200), M.Glass)
		return nil
	end,
}

Props.shelf = {
	w = 5.2,
	d = 1.6,
	container = true,
	build = function(add, cf, rng)
		local body = add(Vector3.new(5, 0.3, 1.4), cf * CFrame.new(0, 0.6, -0.75), rgb(90, 85, 75), M.Metal, "Shelf")
		for _, x in { -2.35, 2.35 } do
			add(Vector3.new(0.3, 7, 1.4), cf * CFrame.new(x, 3.5, -0.75), rgb(90, 85, 75), M.Metal)
		end
		for level = 1, 3 do
			add(Vector3.new(4.4, 0.2, 1.4), cf * CFrame.new(0, 0.6 + level * 2, -0.75), rgb(90, 85, 75), M.Metal)
			for _ = 1, rng:NextInteger(0, 3) do
				local s = rng:NextNumber(0.6, 1.3)
				add(Vector3.new(s, s * 0.8, s), cf * CFrame.new(rng:NextNumber(-1.6, 1.6), 0.7 + level * 2 + s * 0.4 - 2, -0.75), rgb(140, 120, 90), M.Cardboard)
			end
		end
		return body
	end,
}

Props.fileCabinet = {
	w = 2.2,
	d = 2.4,
	container = true,
	build = function(add, cf)
		local body = add(Vector3.new(2, 4.6, 2.2), cf * CFrame.new(0, 2.3, -1.15), rgb(85, 90, 95), M.Metal, "FileCabinet")
		for i = 0, 2 do
			add(Vector3.new(1.6, 0.08, 0.1), cf * CFrame.new(0, 1 + i * 1.4, -2.28), rgb(40, 40, 42), M.Metal)
		end
		return body
	end,
}

Props.morgueDrawers = {
	w = 6.4,
	d = 2.6,
	container = true,
	build = function(add, cf)
		local body = add(Vector3.new(6.2, 8, 2.4), cf * CFrame.new(0, 4, -1.25), rgb(150, 155, 160), M.Metal, "MorgueDrawers")
		for col = -1, 1, 2 do
			for row = 0, 2 do
				add(Vector3.new(2.7, 2.2, 0.1), cf * CFrame.new(col * 1.5, 1.4 + row * 2.5, -2.5), rgb(170, 175, 180), M.Metal)
				add(Vector3.new(1.2, 0.25, 0.25), cf * CFrame.new(col * 1.5, 1.4 + row * 2.5, -2.65), rgb(90, 90, 95), M.Metal)
			end
		end
		return body
	end,
}

Props.labBench = {
	w = 7.2,
	d = 3.2,
	container = true,
	build = function(add, cf, rng)
		local body = add(Vector3.new(7, 3.2, 3), cf * CFrame.new(0, 1.6, -1.55), rgb(75, 80, 88), M.SmoothPlastic, "LabBench")
		add(Vector3.new(7.2, 0.2, 3.2), cf * CFrame.new(0, 3.3, -1.6), rgb(30, 30, 32), M.SmoothPlastic)
		for i = 1, rng:NextInteger(2, 5) do
			local tube = add(Vector3.new(1.2, 0.5, 0.5), cf * CFrame.new(-3 + i * 1.1, 4, -1.6) * CFrame.Angles(0, 0, math.rad(90)), if rng:NextNumber() < 0.5 then rgb(80, 220, 120) else rgb(90, 160, 230), M.Neon)
			tube.Shape = Enum.PartType.Cylinder
			tube.Transparency = 0.3
			tube.CastShadow = false
		end
		return body
	end,
}

Props.cage = {
	w = 4.2,
	d = 4.2,
	build = function(add, cf)
		add(Vector3.new(4, 4, 4), cf * CFrame.new(0, 2, -2.1), rgb(120, 120, 120), M.ForceField)
		return nil
	end,
}

Props.crate = {
	w = 3.2,
	d = 3.2,
	container = true,
	build = function(add, cf, rng)
		local body = add(Vector3.new(3, 3, 3), cf * CFrame.new(0, 1.5, -1.6), rgb(120, 92, 60), M.WoodPlanks, "Crate")
		if rng:NextNumber() < 0.5 then
			add(Vector3.new(2.2, 2.2, 2.2), cf * CFrame.new(0.2, 4.1, -1.5) * CFrame.Angles(0, rng:NextNumber(-0.4, 0.4), 0), rgb(110, 85, 55), M.WoodPlanks)
		end
		return body
	end,
}

Props.boilerTank = {
	w = 5.4,
	d = 5.4,
	build = function(add, cf)
		local tank = add(Vector3.new(7, 5, 5), cf * CFrame.new(0, 3.5, -2.7) * CFrame.Angles(0, 0, math.rad(90)), rgb(95, 70, 55), M.CorrodedMetal, "Boiler")
		tank.Shape = Enum.PartType.Cylinder
		return nil
	end,
}

Props.desk = {
	w = 6.2,
	d = 5,
	container = true,
	build = function(add, cf)
		add(Vector3.new(6, 0.3, 3), cf * CFrame.new(0, 3.1, -1.6), rgb(85, 58, 40), M.Wood)
		local drawers = add(Vector3.new(2, 2.95, 2.8), cf * CFrame.new(1.8, 1.48, -1.6), rgb(75, 50, 35), M.Wood, "Desk")
		add(Vector3.new(0.3, 2.95, 2.8), cf * CFrame.new(-2.7, 1.48, -1.6), rgb(75, 50, 35), M.Wood)
		add(Vector3.new(2, 0.4, 2), cf * CFrame.new(0, 1.8, -4), rgb(40, 30, 25), M.Leather)
		add(Vector3.new(2, 2.4, 0.3), cf * CFrame.new(0, 3.2, -4.9), rgb(40, 30, 25), M.Leather)
		return drawers
	end,
}

Props.bookshelf = {
	w = 5.2,
	d = 1.6,
	build = function(add, cf, rng)
		add(Vector3.new(5, 9, 1.4), cf * CFrame.new(0, 4.5, -0.75), rgb(70, 48, 34), M.Wood)
		for level = 0, 3 do
			local x = -2.2
			while x < 2 do
				local w = rng:NextNumber(0.3, 0.6)
				local h = rng:NextNumber(1.1, 1.6)
				add(Vector3.new(w, h, 1), cf * CFrame.new(x + w / 2, 0.8 + level * 2.1 + h / 2, -1.5), rgb(rng:NextInteger(60, 140), rng:NextInteger(30, 70), rng:NextInteger(25, 60)), M.Fabric)
				x += w + 0.05
			end
		end
		return nil
	end,
}

-- Koridor eşyaları (duvara paralel)
Props.bench = {
	w = 4.6,
	d = 1.6,
	build = function(add, cf)
		add(Vector3.new(4.5, 1.5, 1.4), cf * CFrame.new(0, 0.75, -0.75), rgb(60, 66, 72), M.SmoothPlastic)
		return nil
	end,
}

Props.gurney = {
	w = 7.4,
	d = 3.8,
	build = function(add, cf, rng)
		local base = cf * CFrame.new(0, 0, -1.9) * CFrame.Angles(0, math.rad(90), 0)
		add(Vector3.new(3.4, 0.4, 7), base * CFrame.new(0, 2.6, 0), rgb(165, 170, 175), M.Metal)
		for _, x in { -1.4, 1.4 } do
			for _, z in { -3, 3 } do
				add(Vector3.new(0.25, 2.4, 0.25), base * CFrame.new(x, 1.2, z), rgb(120, 120, 125), M.Metal)
			end
		end
		if rng:NextNumber() < 0.6 then
			add(Vector3.new(2.4, 0.8, 5.8), base * CFrame.new(0, 3.2, 0), rgb(215, 215, 208), M.Fabric)
		end
		return nil
	end,
}

Props.wheelchair = {
	w = 3.2,
	d = 3.8,
	build = function(add, cf, rng)
		local base = cf * CFrame.new(0, 0, -2) * CFrame.Angles(0, rng:NextNumber(-0.35, 0.35), 0)
		add(Vector3.new(2, 0.3, 2), base * CFrame.new(0, 1.8, 0), rgb(40, 40, 45), M.Fabric)
		add(Vector3.new(2, 2.2, 0.3), base * CFrame.new(0, 3, 0.9), rgb(40, 40, 45), M.Fabric)
		for _, x in { -1.1, 1.1 } do
			local wheel = add(Vector3.new(0.2, 2.4, 2.4), base * CFrame.new(x, 1.2, 0.2), rgb(70, 70, 75), M.Metal)
			wheel.Shape = Enum.PartType.Cylinder
		end
		return nil
	end,
}

-- Oda ortası eşyaları: cf oda ortasında zeminde
export type CenterProp = { w: number, d: number, build: (add: AddFn, cf: CFrame, rng: Random) -> () }
local Center: { [string]: CenterProp } = {}

Center.gurney = {
	w = 4,
	d = 8,
	build = function(add, cf, rng)
		Props.gurney.build(add, cf * CFrame.Angles(0, math.rad(90), 0) * CFrame.new(0, 0, 1.9), rng)
	end,
}

Center.autopsy = {
	w = 3.6,
	d = 8,
	build = function(add, cf, rng)
		add(Vector3.new(3, 0.4, 7.5), cf * CFrame.new(0, 3, 0), rgb(165, 170, 175), M.Metal)
		add(Vector3.new(0.6, 3, 0.6), cf * CFrame.new(0, 1.5, 0), rgb(110, 112, 115), M.Metal)
		if rng:NextNumber() < 0.7 then
			add(Vector3.new(2.2, 0.9, 6), cf * CFrame.new(0, 3.6, 0), rgb(215, 215, 208), M.Fabric)
		end
	end,
}

Center.worktable = {
	w = 5.4,
	d = 3.4,
	build = function(add, cf)
		add(Vector3.new(5, 3.2, 3), cf * CFrame.new(0, 1.6, 0), rgb(75, 80, 88), M.SmoothPlastic)
	end,
}

Center.puddles = {
	w = 1,
	d = 1,
	build = function(add, cf, rng)
		for _ = 1, rng:NextInteger(1, 3) do
			local puddle = add(Vector3.new(rng:NextNumber(2, 5), 0.05, rng:NextNumber(2, 4)), cf * CFrame.new(rng:NextNumber(-4, 4), 0.13, rng:NextNumber(-4, 4)), rgb(30, 34, 36), M.Glass)
			puddle.Reflectance = 0.35
			puddle.Transparency = 0.2
			puddle.CanCollide = false
			puddle.CastShadow = false
		end
	end,
}

Center.rug = {
	w = 8,
	d = 6,
	build = function(add, cf)
		local rug = add(Vector3.new(8, 0.05, 6), cf * CFrame.new(0, 0.13, 0), rgb(90, 30, 30), M.Fabric)
		rug.CanCollide = false
	end,
}

Decor.Props = Props
Decor.Center = Center

Decor.Themes = {
	ward = {
		nameKey = "WingWard",
		wall = rgb(168, 178, 158),
		wallMaterial = M.SmoothPlastic,
		ceiling = rgb(120, 122, 116),
		corridorFloor = rgb(88, 92, 86),
		corridorFloorMaterial = M.Marble,
		roomFloor = rgb(108, 102, 92),
		roomFloorMaterial = M.WoodPlanks,
		door = rgb(72, 56, 44),
		doorMaterial = M.Wood,
		props = { "bed", "nightstand", "bed", "cabinet", "ivStand", "locker", "nightstand" },
		center = { "gurney", "none", "none" },
		corridorProps = { "bench", "gurney", "wheelchair", "locker", "locker" },
	},
	morgue = {
		nameKey = "WingMorgue",
		wall = rgb(150, 165, 170),
		wallMaterial = M.SmoothPlastic,
		ceiling = rgb(100, 108, 110),
		corridorFloor = rgb(70, 78, 80),
		corridorFloorMaterial = M.Slate,
		roomFloor = rgb(84, 94, 98),
		roomFloorMaterial = M.Slate,
		door = rgb(130, 138, 142),
		doorMaterial = M.Metal,
		props = { "morgueDrawers", "cabinet", "shelf", "morgueDrawers", "locker" },
		center = { "autopsy", "autopsy", "gurney" },
		corridorProps = { "gurney", "gurney", "bench", "locker", "locker" },
	},
	lab = {
		nameKey = "WingLab",
		wall = rgb(198, 202, 202),
		wallMaterial = M.SmoothPlastic,
		ceiling = rgb(140, 142, 142),
		corridorFloor = rgb(100, 104, 104),
		corridorFloorMaterial = M.Marble,
		roomFloor = rgb(115, 120, 120),
		roomFloorMaterial = M.Marble,
		door = rgb(160, 165, 168),
		doorMaterial = M.Metal,
		props = { "labBench", "shelf", "cabinet", "cage", "labBench", "locker" },
		center = { "worktable", "worktable", "none" },
		corridorProps = { "bench", "crate", "gurney", "locker", "locker" },
	},
	basement = {
		nameKey = "WingBasement",
		wall = rgb(92, 86, 80),
		wallMaterial = M.Concrete,
		ceiling = rgb(60, 58, 55),
		corridorFloor = rgb(55, 53, 50),
		corridorFloorMaterial = M.Concrete,
		roomFloor = rgb(62, 60, 57),
		roomFloorMaterial = M.Concrete,
		door = rgb(90, 70, 55),
		doorMaterial = M.CorrodedMetal,
		props = { "crate", "shelf", "boilerTank", "crate", "locker" },
		center = { "puddles", "puddles", "none" },
		corridorProps = { "crate", "crate", "bench", "locker", "locker" },
		pipes = true,
	},
	office = {
		nameKey = "WingOffice",
		wall = rgb(120, 96, 76),
		wallMaterial = M.WoodPlanks,
		ceiling = rgb(85, 75, 65),
		corridorFloor = rgb(72, 40, 38),
		corridorFloorMaterial = M.Fabric,
		roomFloor = rgb(70, 50, 40),
		roomFloorMaterial = M.Wood,
		door = rgb(80, 52, 36),
		doorMaterial = M.Wood,
		props = { "desk", "fileCabinet", "bookshelf", "cabinet", "fileCabinet", "bookshelf", "locker" },
		center = { "rug", "rug", "none" },
		corridorProps = { "bench", "bench", "wheelchair", "locker", "locker" },
	},
} :: { [string]: Theme }

return Decor
