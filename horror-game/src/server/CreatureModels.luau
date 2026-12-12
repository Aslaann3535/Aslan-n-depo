-- Yaratık modelleri (şimdilik bloklardan; görseller yapılınca modellerle değişecek).
-- Gezgin: uzun, sıska, gözleri sargılı bir hasta. Görmez, duyar.
-- Boss: iri, maskeli, kırmızı gözlü bir doktor. Boynunda kanadın anahtarı asılı.
-- Uzuvlar Motor6D ile bağlıdır; istemci yürüme hareketini kendisi oynatır (Creatures istemci modülü).
-- Model, "Root" parçasına bağlı AlignPosition/AlignOrientation ile sunucuda hareket ettirilir.
local CollectionService = game:GetService("CollectionService")

local CreatureModels = {}

export type Rig = {
	model: Model,
	root: BasePart,
	align: AlignPosition,
	alignOrientation: AlignOrientation,
	hipHeight: number, -- Root'un yerden yüksekliği
	head: BasePart,
	key: BasePart?, -- boss'un boynundaki anahtar
}

local function rgb(r: number, g: number, b: number): Color3
	return Color3.fromRGB(r, g, b)
end

local M = Enum.Material

-- Bütün parçalar dünyanın ortasında, Root yerde (0, hip, 0) olacak şekilde dinlenme duruşunda kurulur.
local function part(parent: Instance, name: string, size: Vector3, cframe: CFrame, color: Color3, material: Enum.Material): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Size = size
	p.CFrame = cframe
	p.Color = color
	p.Material = material
	p.Anchored = false
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.Massless = true
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Parent = parent
	return p
end

local function attach(main: BasePart, extra: BasePart)
	local weld = Instance.new("WeldConstraint")
	weld.Part0 = main
	weld.Part1 = extra
	weld.Parent = extra
end

local function joint(name: string, p0: BasePart, p1: BasePart, at: Vector3)
	local m = Instance.new("Motor6D")
	m.Name = name
	m.Part0 = p0
	m.Part1 = p1
	local world = CFrame.new(at)
	m.C0 = p0.CFrame:Inverse() * world
	m.C1 = p1.CFrame:Inverse() * world
	m.Parent = p0
end

local function newRig(name: string, kind: string, hip: number, rootSize: Vector3): (Model, Part)
	local model = Instance.new("Model")
	model.Name = name
	local root = part(model, "Root", rootSize, CFrame.new(0, hip, 0), rgb(0, 0, 0), M.SmoothPlastic)
	root.Transparency = 1
	root.Massless = false
	model.PrimaryPart = root
	model:SetAttribute("Kind", kind)
	CollectionService:AddTag(model, "Creature")
	return model, root
end

local function finish(model: Model, root: Part, hip: number, head: BasePart, key: BasePart?): Rig
	local attachment = Instance.new("Attachment")
	attachment.Name = "Align"
	attachment.Parent = root
	local align = Instance.new("AlignPosition")
	align.Mode = Enum.PositionAlignmentMode.OneAttachment
	align.Attachment0 = attachment
	align.RigidityEnabled = true
	align.Position = root.Position
	align.Parent = root
	local alignOrientation = Instance.new("AlignOrientation")
	alignOrientation.Mode = Enum.OrientationAlignmentMode.OneAttachment
	alignOrientation.Attachment0 = attachment
	alignOrientation.RigidityEnabled = true
	alignOrientation.CFrame = CFrame.new()
	alignOrientation.Parent = root

	-- Adım sesi (istemci yürüme hareketine göre çalar)
	local step = Instance.new("Sound")
	step.Name = "Step"
	step.SoundId = "rbxasset://sounds/action_footsteps_plastic.mp3"
	step.PlaybackSpeed = if model:GetAttribute("Kind") == "boss" then 0.38 else 0.55
	step.Volume = 1.6
	step.RollOffMinDistance = 8
	step.RollOffMaxDistance = 85
	step.Parent = root

	return {
		model = model,
		root = root,
		align = align,
		alignOrientation = alignOrientation,
		hipHeight = hip,
		head = head,
		key = key,
	}
end

function CreatureModels.hunter(): Rig
	local hip = 3.4
	local model, root = newRig("Hunter", "hunter", hip, Vector3.new(1.6, 0.6, 0.8))
	local skin = rgb(176, 170, 152)
	local gown = rgb(168, 165, 150)
	local dark = rgb(70, 62, 55)

	-- Bacaklar
	for _, side in { -1, 1 } do
		local leg = part(model, if side < 0 then "LeftLeg" else "RightLeg", Vector3.new(0.5, 3.4, 0.5), CFrame.new(side * 0.42, 1.7, 0), skin, M.SmoothPlastic)
		attach(leg, part(model, "Foot", Vector3.new(0.55, 0.22, 1.0), CFrame.new(side * 0.42, 0.11, -0.2), dark, M.SmoothPlastic))
		joint(if side < 0 then "LeftHip" else "RightHip", root, leg, Vector3.new(side * 0.42, 3.35, 0))
	end
	-- Önlüğün eteği bacakların üstünü örter
	attach(root, part(model, "GownSkirt", Vector3.new(1.75, 1.3, 0.95), CFrame.new(0, 3.0, 0), gown, M.Fabric))

	-- Gövde
	local torso = part(model, "Torso", Vector3.new(1.45, 2.6, 0.72), CFrame.new(0, 4.75, 0), skin, M.SmoothPlastic)
	joint("Waist", root, torso, Vector3.new(0, 3.5, 0))
	attach(torso, part(model, "Gown", Vector3.new(1.6, 1.7, 0.85), CFrame.new(0, 4.35, 0), gown, M.Fabric))
	for i = 0, 2 do
		attach(torso, part(model, "Rib", Vector3.new(1.0, 0.08, 0.05), CFrame.new(0, 5.4 + i * 0.25, -0.38), rgb(140, 132, 115), M.SmoothPlastic))
	end

	-- Baş
	local head = part(model, "Head", Vector3.new(0.92, 1.15, 0.98), CFrame.new(0, 6.85, -0.05), skin, M.SmoothPlastic)
	attach(head, part(model, "Neck", Vector3.new(0.34, 0.6, 0.34), CFrame.new(0, 6.2, 0), skin, M.SmoothPlastic))
	attach(head, part(model, "Bandage", Vector3.new(0.98, 0.32, 1.04), CFrame.new(0, 7.02, -0.05), rgb(150, 128, 95), M.Fabric))
	attach(head, part(model, "BandageStain", Vector3.new(0.3, 0.2, 0.04), CFrame.new(-0.18, 6.98, -0.58), rgb(110, 20, 20), M.Fabric))
	attach(head, part(model, "Mouth", Vector3.new(0.62, 0.14, 0.05), CFrame.new(0, 6.55, -0.55), rgb(55, 8, 8), M.SmoothPlastic))
	for i = -2, 2 do
		attach(head, part(model, "Tooth", Vector3.new(0.08, 0.09, 0.04), CFrame.new(i * 0.11, 6.6, -0.57), rgb(215, 205, 175), M.SmoothPlastic))
	end
	joint("Neck", torso, head, Vector3.new(0, 6.0, 0))
	local glow = Instance.new("PointLight")
	glow.Color = rgb(255, 70, 50)
	glow.Range = 7
	glow.Brightness = 0.35
	glow.Shadows = false
	glow.Parent = head

	-- Uzun kollar ve parmaklar
	for _, side in { -1, 1 } do
		local arm = part(model, if side < 0 then "LeftArm" else "RightArm", Vector3.new(0.38, 3.6, 0.38), CFrame.new(side * 0.95, 4.15, 0), skin, M.SmoothPlastic)
		for f = -1, 1 do
			attach(arm, part(model, "Finger", Vector3.new(0.09, 0.95, 0.09), CFrame.new(side * 0.95 + f * 0.11, 1.95, f * 0.06), skin, M.SmoothPlastic))
			attach(arm, part(model, "Nail", Vector3.new(0.1, 0.12, 0.1), CFrame.new(side * 0.95 + f * 0.11, 1.45, f * 0.06), dark, M.SmoothPlastic))
		end
		attach(arm, part(model, "Sleeve", Vector3.new(0.5, 0.9, 0.5), CFrame.new(side * 0.95, 5.5, 0), gown, M.Fabric))
		joint(if side < 0 then "LeftShoulder" else "RightShoulder", torso, arm, Vector3.new(side * 0.95, 5.95, 0))
	end

	return finish(model, root, hip, head, nil)
end

function CreatureModels.boss(coat: Color3): Rig
	local hip = 4.2
	local model, root = newRig("Boss", "boss", hip, Vector3.new(2.4, 0.8, 1.2))
	local skin = rgb(150, 132, 118)
	local mask = rgb(115, 165, 155)
	local blood = rgb(95, 12, 12)

	for _, side in { -1, 1 } do
		local leg = part(model, if side < 0 then "LeftLeg" else "RightLeg", Vector3.new(1.0, 4.2, 1.0), CFrame.new(side * 0.75, 2.1, 0), rgb(45, 45, 50), M.Fabric)
		attach(leg, part(model, "Shoe", Vector3.new(1.05, 0.4, 1.5), CFrame.new(side * 0.75, 0.2, -0.2), rgb(20, 20, 20), M.SmoothPlastic))
		joint(if side < 0 then "LeftHip" else "RightHip", root, leg, Vector3.new(side * 0.75, 4.1, 0))
	end
	attach(root, part(model, "CoatSkirt", Vector3.new(3.3, 2.2, 1.95), CFrame.new(0, 3.5, 0), coat, M.Fabric))

	local torso = part(model, "Torso", Vector3.new(3.2, 3.4, 1.8), CFrame.new(0, 5.9, 0), coat, M.Fabric)
	joint("Waist", root, torso, Vector3.new(0, 4.3, 0))
	for _, s in { { -0.7, 5.4, 0.9, 1.3 }, { 0.6, 6.4, 0.6, 0.8 }, { 0.2, 4.9, 1.1, 0.5 } } do
		attach(torso, part(model, "Blood", Vector3.new(s[3], s[4], 0.05), CFrame.new(s[1], s[2], -0.92), blood, M.SmoothPlastic))
	end

	local head = part(model, "Head", Vector3.new(1.5, 1.7, 1.5), CFrame.new(0, 8.5, 0), skin, M.SmoothPlastic)
	attach(head, part(model, "Mask", Vector3.new(1.45, 0.8, 0.15), CFrame.new(0, 8.15, -0.78), mask, M.Fabric))
	attach(head, part(model, "Cap", Vector3.new(1.6, 0.5, 1.6), CFrame.new(0, 9.4, 0), mask, M.Fabric))
	for _, side in { -1, 1 } do
		attach(head, part(model, "Eye", Vector3.new(0.26, 0.14, 0.08), CFrame.new(side * 0.33, 8.8, -0.76), rgb(255, 40, 30), M.Neon))
	end
	joint("Neck", torso, head, Vector3.new(0, 7.6, 0))
	local glow = Instance.new("PointLight")
	glow.Name = "Glow"
	glow.Color = rgb(255, 50, 40)
	glow.Range = 16
	glow.Brightness = 1.2
	glow.Shadows = false
	glow.Parent = head

	local arms = {}
	for _, side in { -1, 1 } do
		local arm = part(model, if side < 0 then "LeftArm" else "RightArm", Vector3.new(0.95, 4.3, 0.95), CFrame.new(side * 2.1, 5.15, 0), coat, M.Fabric)
		attach(arm, part(model, "Hand", Vector3.new(0.9, 0.8, 0.9), CFrame.new(side * 2.1, 2.6, 0), skin, M.SmoothPlastic))
		joint(if side < 0 then "LeftShoulder" else "RightShoulder", torso, arm, Vector3.new(side * 2.1, 7.2, 0))
		arms[side] = arm
	end
	-- Sağ elde satır
	attach(arms[1], part(model, "Handle", Vector3.new(0.3, 1.0, 0.3), CFrame.new(2.1, 2.3, -0.35), rgb(40, 30, 25), M.Wood))
	attach(arms[1], part(model, "Blade", Vector3.new(0.12, 1.5, 1.5), CFrame.new(2.1, 1.6, -0.95), rgb(165, 165, 170), M.Metal))

	-- Boyunda zincirle anahtar
	attach(torso, part(model, "Chain", Vector3.new(1.6, 0.08, 0.08), CFrame.new(0, 7.45, -0.92), rgb(120, 120, 125), M.Metal))
	local key = part(model, "BossKey", Vector3.new(0.3, 1.2, 0.15), CFrame.new(0, 6.8, -1.0), rgb(212, 175, 55), M.Metal)
	attach(torso, key)

	return finish(model, root, hip, head, key)
end

-- Kanat temasına göre boss önlüğünün rengi
CreatureModels.BossCoats = {
	ward = rgb(205, 200, 188),
	morgue = rgb(120, 130, 140),
	lab = rgb(95, 130, 95),
	basement = rgb(110, 85, 65),
	office = rgb(215, 212, 205),
}

return CreatureModels
