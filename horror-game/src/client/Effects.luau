-- Görsel efektler: asansör kapısı animasyonu, ekran yazıları, titreyen lambalar.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Remotes = require(Shared:WaitForChild("Remotes"))
local Text = require(Shared:WaitForChild("Text"))
local Sfx = require(script.Parent:WaitForChild("Sfx"))

local player = Players.LocalPlayer

-- Zamanlama: sunucu oyuncuları 1.6 sn sonra haritaya ışınlar (GameService ELEVATOR_CLOSE_TIME).
local CLOSE_TIME = 0.9 -- kapılar bu sürede kapanır
local RIDE_TIME = 2.8 -- kapalı kapılarla iniş (sarsıntı; harita bu sırada kurulur)
local OPEN_TIME = 1.4 -- kapılar açılır

local Effects = {}

local gui: ScreenGui
local caption: TextLabel
local leftDoor: Frame
local rightDoor: Frame
local playing = false

local function showCaption(text: string, duration: number)
	caption.Text = text
	caption.TextTransparency = 1
	TweenService:Create(caption, TweenInfo.new(0.6), { TextTransparency = 0 }):Play()
	task.delay(duration, function()
		if caption.Text == text then
			TweenService:Create(caption, TweenInfo.new(1), { TextTransparency = 1 }):Play()
		end
	end)
end

-- Metal kapı yarısı: koyu çelik, yatay çizgiler, ortada birleşme kenarı.
local function makeDoor(side: "left" | "right"): Frame
	local door = Instance.new("Frame")
	door.Name = if side == "left" then "LeftDoor" else "RightDoor"
	door.BackgroundColor3 = Color3.fromRGB(58, 60, 60)
	door.BorderSizePixel = 0
	door.Size = UDim2.fromScale(0.5, 1)
	door.AnchorPoint = Vector2.new(if side == "left" then 1 else 0, 0)
	door.Position = UDim2.fromScale(if side == "left" then 0 else 1, 0)
	door.ZIndex = 5
	door.Visible = false
	door.Parent = gui

	local gradient = Instance.new("UIGradient")
	gradient.Rotation = if side == "left" then 0 else 180
	gradient.Color = ColorSequence.new({
		ColorSequenceKeypoint.new(0, Color3.fromRGB(70, 72, 72)),
		ColorSequenceKeypoint.new(0.85, Color3.fromRGB(48, 50, 50)),
		ColorSequenceKeypoint.new(1, Color3.fromRGB(28, 29, 29)),
	})
	gradient.Parent = door

	-- Yatay paneller
	for i = 1, 5 do
		local line = Instance.new("Frame")
		line.BackgroundColor3 = Color3.fromRGB(20, 20, 20)
		line.BackgroundTransparency = 0.4
		line.BorderSizePixel = 0
		line.Size = UDim2.new(0.9, 0, 0, 2)
		line.Position = UDim2.new(0.05, 0, i / 6, 0)
		line.ZIndex = 6
		line.Parent = door
	end

	-- Ortadaki birleşme kenarı
	local edge = Instance.new("Frame")
	edge.BackgroundColor3 = Color3.fromRGB(12, 12, 12)
	edge.BorderSizePixel = 0
	edge.Size = UDim2.new(0, 4, 1, 0)
	edge.AnchorPoint = Vector2.new(if side == "left" then 1 else 0, 0)
	edge.Position = UDim2.fromScale(if side == "left" then 1 else 0, 0)
	edge.ZIndex = 6
	edge.Parent = door

	-- "13" plakasının yarısı
	local plate = Instance.new("TextLabel")
	plate.BackgroundTransparency = 1
	plate.Font = Enum.Font.SpecialElite
	plate.Text = if side == "left" then "1" else "3"
	plate.TextColor3 = Color3.fromRGB(150, 40, 35)
	plate.TextTransparency = 0.25
	plate.TextScaled = true
	plate.Size = UDim2.fromScale(0.18, 0.14)
	plate.AnchorPoint = Vector2.new(if side == "left" then 1 else 0, 0.5)
	plate.Position = UDim2.fromScale(if side == "left" then 0.97 else 0.03, 0.28)
	plate.ZIndex = 7
	plate.Parent = door

	return door
end

local function shakeCamera(duration: number, strength: number)
	local started = os.clock()
	while os.clock() - started < duration do
		local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
		if humanoid then
			local fall = 1 - (os.clock() - started) / duration
			humanoid.CameraOffset = Vector3.new(math.random() - 0.5, math.random() - 0.5, 0) * strength * fall
		end
		task.wait(0.03)
	end
	local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
	if humanoid then
		humanoid.CameraOffset = Vector3.zero
	end
end

-- Ekranı sallar (kapılar da hafifçe titrer)
local function shakeDoors(duration: number, pixels: number)
	local started = os.clock()
	while os.clock() - started < duration do
		local fall = 1 - (os.clock() - started) / duration
		local dx = math.floor((math.random() - 0.5) * pixels * fall)
		local dy = math.floor((math.random() - 0.5) * pixels * fall)
		leftDoor.Position = UDim2.new(0.5, dx, 0, dy)
		rightDoor.Position = UDim2.new(0.5, dx, 0, dy)
		task.wait(0.03)
	end
	leftDoor.Position = UDim2.fromScale(0.5, 0)
	rightDoor.Position = UDim2.fromScale(0.5, 0)
end

local function playElevator()
	if playing then
		return
	end
	playing = true

	-- Kapılar kenarlardan kapanır
	leftDoor.Position = UDim2.fromScale(0, 0)
	rightDoor.Position = UDim2.fromScale(1, 0)
	leftDoor.Visible = true
	rightDoor.Visible = true
	local info = TweenInfo.new(CLOSE_TIME, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	TweenService:Create(leftDoor, info, { Position = UDim2.fromScale(0.5, 0) }):Play()
	TweenService:Create(rightDoor, info, { Position = UDim2.fromScale(0.5, 0) }):Play()
	task.wait(CLOSE_TIME)

	-- Metal çarpma: ses + sert sarsıntı
	Sfx.play("ElevatorClang", 1)
	task.spawn(shakeDoors, 0.35, 28)
	task.spawn(shakeCamera, 0.35, 0.6)
	task.wait(0.4)

	-- İniş: hafif sürekli sarsıntı
	Sfx.play("ElevatorRumble", 0.6)
	showCaption(Text.get("ElevatorDown"), RIDE_TIME - 0.4)
	task.spawn(shakeDoors, RIDE_TIME - 0.4, 6)
	shakeCamera(RIDE_TIME - 0.4, 0.15)

	-- Durma darbesi, sonra kapılar açılır
	Sfx.play("ElevatorClang", 0.5)
	task.spawn(shakeCamera, 0.2, 0.35)
	shakeDoors(0.2, 12)
	local openInfo = TweenInfo.new(OPEN_TIME, Enum.EasingStyle.Quad, Enum.EasingDirection.InOut)
	TweenService:Create(leftDoor, openInfo, { Position = UDim2.fromScale(0, 0) }):Play()
	TweenService:Create(rightDoor, openInfo, { Position = UDim2.fromScale(1, 0) }):Play()
	task.wait(OPEN_TIME)
	leftDoor.Visible = false
	rightDoor.Visible = false
	playing = false
end

local function startFlicker()
	local rng = Random.new()
	task.spawn(function()
		while true do
			task.wait(0.08)
			for _, light in CollectionService:GetTagged("Flicker") do
				if light:IsA("Light") and rng:NextNumber() < 0.15 then
					light.Enabled = not light.Enabled
					local lamp = light.Parent
					if lamp and lamp:IsA("BasePart") then
						lamp.Material = if light.Enabled then Enum.Material.Neon else Enum.Material.SmoothPlastic
					end
				end
			end
		end
	end)
end

function Effects.init()
	gui = Instance.new("ScreenGui")
	gui.Name = "Ward13Effects"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 10
	gui.Parent = player:WaitForChild("PlayerGui")

	leftDoor = makeDoor("left")
	rightDoor = makeDoor("right")

	caption = Instance.new("TextLabel")
	caption.BackgroundTransparency = 1
	caption.Font = Enum.Font.SpecialElite
	caption.TextColor3 = Color3.fromRGB(220, 200, 180)
	caption.TextStrokeTransparency = 0.5
	caption.TextScaled = true
	caption.TextTransparency = 1
	caption.Size = UDim2.new(0.6, 0, 0, 40)
	caption.Position = UDim2.fromScale(0.2, 0.62)
	caption.Text = ""
	caption.ZIndex = 10
	caption.Parent = gui

	Remotes.get("Elevator").OnClientEvent:Connect(function()
		task.spawn(playElevator)
	end)
	Remotes.get("Notify").OnClientEvent:Connect(function(key: string, value: string?)
		local text = Text.get(key)
		if value ~= nil then
			local shown = tostring(value)
			if string.sub(shown, 1, 1) == "@" then
				shown = Text.get(string.sub(shown, 2)) -- değer de bir yazı anahtarı (ör. kanat adı)
			end
			text = string.format(text, shown)
		end
		showCaption(text, 4)
	end)

	startFlicker()
end

return Effects
