-- El feneri modeli: hem karakterin eline (sunucu, herkes görür) hem birinci şahıs görünümüne (istemci) aynı model.
-- Modelin "Grip" parçası (görünmez) gövdenin ortasıdır; fener Grip'in -Z yönüne (ileri) bakar.
-- "LightPoint" görünmez küçük parçadır: ışık onun ön yüzünden çıkar. "Lens" açıkken parlar.
local FlashlightModel = {}

local BODY_LEN = 1.0
local BODY_DIA = 0.26
local HEAD_LEN = 0.34
local HEAD_DIA = 0.4

local LENS_ON = Color3.fromRGB(255, 246, 220)
local LENS_OFF = Color3.fromRGB(70, 72, 76)

-- Silindirler X ekseninde uzanır; bunu ileri (Z) eksenine çevirir.
local ALONG_Z = CFrame.Angles(0, math.rad(90), 0)

local function part(model: Model, name: string, size: Vector3, cframe: CFrame, color: Color3, material: Enum.Material, cylinder: boolean?): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Size = size
	p.CFrame = cframe
	p.Color = color
	p.Material = material
	if cylinder then
		p.Shape = Enum.PartType.Cylinder
	end
	p.Anchored = false
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Massless = true
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Parent = model
	return p
end

local function weld(a: BasePart, b: BasePart)
	local w = Instance.new("WeldConstraint")
	w.Part0 = a
	w.Part1 = b
	w.Parent = a
end

-- Yeni fener modeli yapar. Parçalar kaynaklıdır; Grip'i taşımak hepsini taşır.
function FlashlightModel.new(): Model
	local model = Instance.new("Model")
	model.Name = "HandFlashlight"
	local metal = Color3.fromRGB(38, 40, 44)
	local base = CFrame.new()

	local grip = part(model, "Grip", Vector3.new(0.1, 0.1, 0.1), base, metal, Enum.Material.SmoothPlastic)
	grip.Transparency = 1
	model.PrimaryPart = grip
	local body = part(model, "Body", Vector3.new(BODY_LEN, BODY_DIA, BODY_DIA), base * ALONG_Z, metal, Enum.Material.Metal, true)

	local headZ = -(BODY_LEN / 2 + HEAD_LEN / 2)
	local head = part(model, "Head", Vector3.new(HEAD_LEN, HEAD_DIA, HEAD_DIA), base * CFrame.new(0, 0, headZ) * ALONG_Z, metal, Enum.Material.Metal, true)
	-- Gövde ile kafa arasında koni yerine ince bir halka
	local neck = part(model, "Neck", Vector3.new(0.08, (BODY_DIA + HEAD_DIA) / 2, (BODY_DIA + HEAD_DIA) / 2), base * CFrame.new(0, 0, -(BODY_LEN / 2) + 0.02) * ALONG_Z, metal, Enum.Material.Metal, true)
	local lensZ = -(BODY_LEN / 2 + HEAD_LEN) - 0.01
	local lens = part(model, "Lens", Vector3.new(0.04, HEAD_DIA - 0.06, HEAD_DIA - 0.06), base * CFrame.new(0, 0, lensZ) * ALONG_Z, LENS_OFF, Enum.Material.Glass, true)
	-- Arkadaki kapak ve üstteki düğme
	local cap = part(model, "Cap", Vector3.new(0.1, BODY_DIA + 0.04, BODY_DIA + 0.04), base * CFrame.new(0, 0, BODY_LEN / 2) * ALONG_Z, Color3.fromRGB(25, 25, 28), Enum.Material.SmoothPlastic, true)
	local button = part(model, "Button", Vector3.new(0.1, 0.06, 0.16), base * CFrame.new(0, BODY_DIA / 2, -0.15), Color3.fromRGB(150, 30, 30), Enum.Material.SmoothPlastic)
	-- Kaymaz sap çizgileri
	for i = 0, 2 do
		local z = 0.1 + i * 0.12
		local ring = part(model, "Ring", Vector3.new(0.04, BODY_DIA + 0.02, BODY_DIA + 0.02), base * CFrame.new(0, 0, z) * ALONG_Z, Color3.fromRGB(22, 22, 24), Enum.Material.SmoothPlastic, true)
		weld(grip, ring)
	end

	local lightPoint = part(model, "LightPoint", Vector3.new(0.1, 0.1, 0.1), base * CFrame.new(0, 0, lensZ - 0.1), metal, Enum.Material.SmoothPlastic)
	lightPoint.Transparency = 1

	for _, p in { body, head, neck, lens, cap, button, lightPoint } do
		weld(grip, p)
	end
	return model
end

-- Fener modelinin camını açık/kapalı göster.
function FlashlightModel.setLens(model: Model, on: boolean)
	local lens = model:FindFirstChild("Lens") :: BasePart?
	if lens then
		lens.Color = if on then LENS_ON else LENS_OFF
		lens.Material = if on then Enum.Material.Neon else Enum.Material.Glass
	end
end

-- Fener ışığının ayarları (sunucu ve istemci aynı değerleri kullanır).
FlashlightModel.Range = 60
FlashlightModel.Angle = 58
FlashlightModel.Brightness = 6
FlashlightModel.Color = Color3.fromRGB(255, 244, 214)

function FlashlightModel.makeLight(parent: Instance): SpotLight
	local light = Instance.new("SpotLight")
	light.Name = "Flashlight"
	light.Face = Enum.NormalId.Front
	light.Range = FlashlightModel.Range
	light.Angle = FlashlightModel.Angle
	light.Brightness = FlashlightModel.Brightness
	light.Shadows = true
	light.Color = FlashlightModel.Color
	light.Enabled = false
	light.Parent = parent
	return light
end

return FlashlightModel
