-- Yaratık modelleri.
-- Gezgin: iskelet gibi sıska, kolları yere kadar uzun, gözleri sargılı, çenesi sarkık bir yaratık. Görmez, duyar.
--   ServerStorage.Assets.Hunter varsa (Blender'dan gelen model, horror-game/blender/hunter.py) o kullanılır,
--   yoksa bloklardan yapılmış yedek model.
-- Boss: iri, maskeli, kırmızı gözlü bir doktor. Boynunda kanadın anahtarı asılı.
-- Uzuvlar Motor6D ile bağlıdır; istemci yürüme hareketini kendisi oynatır (Creatures istemci modülü).
-- Model, "Root" parçasına bağlı AlignPosition/AlignOrientation ile sunucuda hareket ettirilir.
local CollectionService = game:GetService("CollectionService")
local ServerStorage = game:GetService("ServerStorage")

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

-- Blender modeli: parçalar "<Grup>_<Malzeme>", işaretler Origin/RootPoint/Front/J_<eklem>.
-- İşaretlerden modelin yönü ve ölçeği bulunur, Studio'ya nasıl gelmiş olursa olsun yaratığın ölçüsüne getirilir.
local GROUPS = { Pelvis = true, Torso = true, Head = true, LeftArm = true, RightArm = true, LeftLeg = true, RightLeg = true }
local JOINTS = { "Waist", "Neck", "LeftShoulder", "RightShoulder", "LeftHip", "RightHip" }
local LOOK: { [string]: { Color3 | Enum.Material } } = {
	Skin = { rgb(92, 80, 68), M.Concrete }, -- kurumuş, koyu gri-kahve deri; mat ve pürüzlü (parlamaz)
	Gown = { rgb(72, 68, 60), M.Fabric }, -- belde kalan paçavra
	Bandage = { rgb(160, 145, 115), M.Fabric },
	Blood = { rgb(70, 8, 6), M.SmoothPlastic },
	Mouth = { rgb(10, 3, 3), M.SmoothPlastic },
	Teeth = { rgb(185, 165, 120), M.SmoothPlastic },
	Nails = { rgb(30, 26, 22), M.SmoothPlastic },
	Band = { rgb(225, 225, 218), M.SmoothPlastic },
	Dirt = { rgb(62, 46, 32), M.SmoothPlastic },
}

type Piece = { source: BasePart, group: string, kind: string, cframe: CFrame, size: Vector3 }
export type Asset = { pieces: { Piece }, joints: { [string]: Vector3 }, headCenter: Vector3? }

-- Ham modeli okur; eksik bir şey varsa nedenini söyler ve nil döner (yedek model kullanılır).
function CreatureModels.readAsset(asset: Instance, hip: number): (Asset?, string?)
	local markers: { [string]: Vector3 } = {}
	local meshes: { BasePart } = {}
	for _, d in asset:GetDescendants() do
		if d:IsA("BasePart") then
			local name = d.Name
			if name == "Origin" or name == "RootPoint" or name == "Front" or name == "HeadCenter" or string.sub(name, 1, 2) == "J_" then
				markers[name] = d.Position
			else
				local group = string.match(name, "^(%a+)_%a+")
				if group and GROUPS[group] then
					table.insert(meshes, d)
				end
			end
		end
	end
	for _, name in { "Origin", "RootPoint", "Front" } do
		if not markers[name] then
			return nil, "işaret yok: " .. name
		end
	end
	for _, j in JOINTS do
		if not markers["J_" .. j] then
			return nil, "eklem işareti yok: J_" .. j
		end
	end
	if #meshes == 0 then
		return nil, "parça yok"
	end
	local origin = markers.Origin
	local upVec = markers.RootPoint - origin
	local measured = upVec.Magnitude
	if measured < 1e-4 then
		return nil, "Origin ve RootPoint aynı yerde"
	end
	local up = upVec.Unit
	local fwd = markers.Front - origin
	fwd -= up * fwd:Dot(up)
	if fwd.Magnitude < 1e-4 then
		return nil, "Front işareti yanlış yerde"
	end
	local back = -fwd.Unit
	local frame = CFrame.fromMatrix(origin, up:Cross(back), up, back)
	local scale = hip / measured

	local joints = {}
	for _, j in JOINTS do
		joints[j] = frame:PointToObjectSpace(markers["J_" .. j]) * scale
	end
	local pieces = {}
	for _, mesh in meshes do
		local group, kind = string.match(mesh.Name, "^(%a+)_(%a+)")
		local rel = frame:ToObjectSpace(mesh.CFrame)
		table.insert(pieces, {
			source = mesh,
			group = group :: string,
			kind = kind :: string,
			cframe = CFrame.new(rel.Position * scale) * rel.Rotation,
			size = mesh.Size * scale,
		})
	end
	local headCenter = if markers.HeadCenter then frame:PointToObjectSpace(markers.HeadCenter) * scale else nil
	return { pieces = pieces, joints = joints, headCenter = headCenter }, nil
end

local hunterAsset: Asset? = nil
local hunterChecked = false

local function loadHunterAsset(hip: number): Asset?
	if not hunterChecked then
		hunterChecked = true
		local folder = ServerStorage:FindFirstChild("Assets")
		local asset = folder and folder:FindFirstChild("Hunter")
		if asset then
			local data, problem = CreatureModels.readAsset(asset, hip)
			if data then
				hunterAsset = data
			else
				warn("[Ward13] Assets.Hunter kullanılamadı (" .. tostring(problem) .. "), blok model kullanılıyor")
			end
		end
	end
	return hunterAsset
end

-- Blender modelinden yaratık: görünmez gövde parçalarına (eklemlerin bağlandığı) mesh'ler kaynaklanır.
local function hunterFromAsset(data: Asset, hip: number): Rig
	local model, root = newRig("Hunter", "hunter", hip, Vector3.new(1.6, 0.6, 0.8))
	local j = data.joints
	local function proxy(name: string, at: Vector3): Part
		local p = part(model, name, Vector3.new(0.3, 0.3, 0.3), CFrame.new(at), rgb(0, 0, 0), M.SmoothPlastic)
		p.Transparency = 1
		return p
	end
	local torso = proxy("Torso", Vector3.new(0, (j.Waist.Y + j.Neck.Y) / 2, 0))
	local head = proxy("Head", data.headCenter or j.Neck + Vector3.new(0, 0.85, -0.05))
	local bones: { [string]: BasePart } = {
		Pelvis = root,
		Torso = torso,
		Head = head,
		LeftArm = proxy("LeftArm", j.LeftShoulder - Vector3.new(0, 1.8, 0)),
		RightArm = proxy("RightArm", j.RightShoulder - Vector3.new(0, 1.8, 0)),
		LeftLeg = proxy("LeftLeg", Vector3.new(j.LeftHip.X, j.LeftHip.Y / 2, j.LeftHip.Z)),
		RightLeg = proxy("RightLeg", Vector3.new(j.RightHip.X, j.RightHip.Y / 2, j.RightHip.Z)),
	}
	for _, piece in data.pieces do
		local mesh = piece.source:Clone()
		for _, child in mesh:GetChildren() do
			if not child:IsA("DataModelMesh") then
				child:Destroy() -- içe aktarmadan gelen SurfaceAppearance, kaynak vb.
			end
		end
		mesh.Name = piece.group .. "_" .. piece.kind
		mesh.Anchored = false
		mesh.CanCollide = false
		mesh.CanQuery = false
		mesh.CanTouch = false
		mesh.Massless = true
		mesh.CastShadow = piece.kind == "Skin" or piece.kind == "Gown"
		mesh.Size = piece.size
		mesh.CFrame = piece.cframe
		local look = LOOK[piece.kind]
		if look then
			mesh.Color = look[1] :: Color3
			mesh.Material = look[2] :: Enum.Material
		end
		if mesh:IsA("MeshPart") then
			mesh.TextureID = ""
		end
		mesh.Parent = model
		attach(bones[piece.group], mesh)
	end
	joint("LeftHip", root, bones.LeftLeg, j.LeftHip)
	joint("RightHip", root, bones.RightLeg, j.RightHip)
	joint("Waist", root, torso, j.Waist)
	joint("Neck", torso, head, j.Neck)
	joint("LeftShoulder", torso, bones.LeftArm, j.LeftShoulder)
	joint("RightShoulder", torso, bones.RightArm, j.RightShoulder)

	local glow = Instance.new("PointLight")
	glow.Color = rgb(255, 70, 50)
	glow.Range = 7
	glow.Brightness = 0.3
	glow.Shadows = false
	glow.Parent = head
	return finish(model, root, hip, head, nil)
end

function CreatureModels.hunter(): Rig
	local hip = 3.4
	local data = loadHunterAsset(hip)
	if data then
		return hunterFromAsset(data, hip)
	end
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
