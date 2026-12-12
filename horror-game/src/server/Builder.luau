-- Parçalardan oda kurma yardımcıları. Blender modelleri gelene kadar odalar düz bloklardan oluşur.
-- Oda yerel düzeni: giriş (arka duvar) z = 0'da, oda -Z yönünde uzanır, zemin üstü y = 0.
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))

local WALL_T = 1
local EXIT_INSET = 5 -- yan kapının ortası odanın uzak duvarına bu kadar yakın durur

export type Palette = {
	wall: Color3,
	wallMaterial: Enum.Material,
	floor: Color3,
	floorMaterial: Enum.Material,
	ceiling: Color3,
	prop: Color3,
}

local Builder = {}

function Builder.part(props: { [string]: any }): Part
	local parent = props.Parent
	props.Parent = nil
	local part = Instance.new("Part")
	part.Anchored = true
	part.TopSurface = Enum.SurfaceType.Smooth
	part.BottomSurface = Enum.SurfaceType.Smooth
	part.Material = Enum.Material.SmoothPlastic
	for key, value in props do
		(part :: any)[key] = value
	end
	part.Parent = parent
	return part
end

-- Bir parçanın yüzüne yazı yazar.
function Builder.label(part: BasePart, face: Enum.NormalId, text: string, color: Color3?, font: Enum.Font?): TextLabel
	local gui = Instance.new("SurfaceGui")
	gui.Face = face
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = 40
	gui.LightInfluence = 1
	local label = Instance.new("TextLabel")
	label.Size = UDim2.fromScale(1, 1)
	label.BackgroundTransparency = 1
	label.TextScaled = true
	label.Font = font or Enum.Font.SpecialElite
	label.TextColor3 = color or Color3.fromRGB(225, 215, 190)
	label.Text = text
	label.Parent = gui
	gui.Parent = part
	return label
end

-- Yan kapının odanın girişinden uzaklığı (yerel -Z). Uzak uca yakın olması odaların birbirine taşmasını önler.
function Builder.sideDoorDepth(length: number): number
	return math.max(length / 2, length - EXIT_INSET)
end

-- Odanın çıkış kapısının dünya CFrame'i. Bakış yönü bir sonraki odaya doğrudur.
function Builder.exitCFrame(origin: CFrame, width: number, length: number, side: string?): CFrame?
	local depth = Builder.sideDoorDepth(length)
	if side == "front" then
		return origin * CFrame.new(0, 0, -length)
	elseif side == "left" then
		return origin * CFrame.new(-width / 2, 0, -depth) * CFrame.Angles(0, math.rad(90), 0)
	elseif side == "right" then
		return origin * CFrame.new(width / 2, 0, -depth) * CFrame.Angles(0, math.rad(-90), 0)
	end
	return nil
end

local Room = {}
Room.__index = Room

export type Room = typeof(setmetatable(
	{} :: {
		model: Model,
		origin: CFrame,
		width: number,
		length: number,
		height: number,
		palette: Palette,
	},
	Room
))

function Builder.newRoom(name: string, origin: CFrame, width: number, length: number, height: number, palette: Palette): Room
	local model = Instance.new("Model")
	model.Name = name
	return setmetatable({
		model = model,
		origin = origin,
		width = width,
		length = length,
		height = height,
		palette = palette,
	}, Room)
end

-- Odanın yerel koordinatında bir parça ekler.
function Room.add(self: Room, size: Vector3, localCFrame: CFrame, props: { [string]: any }?): Part
	local p = props or {}
	p.Size = size
	p.CFrame = self.origin * localCFrame
	p.Parent = p.Parent or self.model
	p.Color = p.Color or self.palette.prop
	return Builder.part(p)
end

-- Duvar: localCFrame duvarın ortası, duvar yerel X ekseni boyunca uzanır.
-- opening ise kapı boşluğu bırakır; boşluğun ortası duvar ortasından yerel X'te openingOffset kadar kaymıştır.
function Room.wall(self: Room, localCFrame: CFrame, length: number, opening: boolean, openingOffset: number?)
	local h = self.height
	local props = function()
		return { Color = self.palette.wall, Material = self.palette.wallMaterial, Name = "Wall" }
	end
	if not opening then
		self:add(Vector3.new(length + WALL_T, h, WALL_T), localCFrame, props())
		return
	end
	local dw, dh = Config.DoorWidth, Config.DoorHeight
	local center = openingOffset or 0
	local halfLength = length / 2 + WALL_T / 2
	-- Boşluğun iki yanındaki duvar parçaları: [-halfLength, center - dw/2] ve [center + dw/2, halfLength]
	for _, range in { { -halfLength, center - dw / 2 }, { center + dw / 2, halfLength } } do
		local size = range[2] - range[1]
		if size > 0.05 then
			self:add(Vector3.new(size, h, WALL_T), localCFrame * CFrame.new((range[1] + range[2]) / 2, 0, 0), props())
		end
	end
	self:add(Vector3.new(dw, h - dh, WALL_T), localCFrame * CFrame.new(center, dh / 2, 0), props())
end

-- Zemin, tavan ve dört duvar. backOpen girişte kapı boşluğu, exitSide çıkış duvarı ("front", "left", "right" ya da nil).
function Room.shell(self: Room, backOpen: boolean, exitSide: string?)
	local w, l, h = self.width, self.length, self.height
	local p = self.palette
	self:add(Vector3.new(w + 1, 1, l + 1), CFrame.new(0, -0.5, -l / 2), {
		Name = "Floor",
		Color = p.floor,
		Material = p.floorMaterial,
	})
	self:add(Vector3.new(w + 1, 1, l + 1), CFrame.new(0, h + 0.5, -l / 2), {
		Name = "Ceiling",
		Color = p.ceiling,
		Material = Enum.Material.Concrete,
	})
	self:wall(CFrame.new(0, h / 2, 0), w, backOpen)
	self:wall(CFrame.new(0, h / 2, -l), w, exitSide == "front")
	-- Sol duvarın yerel +X'i dünyada -Z'ye, sağ duvarınki +Z'ye bakar; yan kapı uzak uca doğru kayar.
	local shift = Builder.sideDoorDepth(l) - l / 2
	self:wall(CFrame.new(-w / 2, h / 2, -l / 2) * CFrame.Angles(0, math.rad(90), 0), l, exitSide == "left", shift)
	self:wall(CFrame.new(w / 2, h / 2, -l / 2) * CFrame.Angles(0, math.rad(-90), 0), l, exitSide == "right", -shift)
end

-- Tavan lambası. mode: "on", "off", "flicker" (istemci titretir) ya da "red".
function Room.lamp(self: Room, localPosition: Vector3, mode: string)
	local lamp = self:add(Vector3.new(4, 0.3, 1.5), CFrame.new(localPosition), {
		Name = "Lamp",
		Color = Color3.fromRGB(230, 236, 222),
		Material = Enum.Material.Neon,
		CastShadow = false,
	})
	local light = Instance.new("PointLight")
	light.Range = 20
	light.Brightness = 1.2
	light.Shadows = true
	light.Color = Color3.fromRGB(215, 235, 210)
	if mode == "off" then
		light.Enabled = false
		lamp.Material = Enum.Material.SmoothPlastic
		lamp.Color = Color3.fromRGB(55, 55, 55)
	elseif mode == "red" then
		light.Color = Color3.fromRGB(255, 40, 30)
		light.Brightness = 1.6
		lamp.Color = Color3.fromRGB(255, 60, 50)
	elseif mode == "flicker" then
		CollectionService:AddTag(light, "Flicker")
	end
	light.Parent = lamp
end

return Builder
