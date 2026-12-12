-- Kendi E göstergemiz (tasarım: docs/e-gostergesi-ornekler.png, "1 · Yuvarlak").
-- Koyu yuvarlak içinde tuş harfi, altında yazı. Basılı tutulan işlerde etrafındaki noktalar sırayla dolar.
-- Sadece Style = Custom olan ProximityPrompt'lar için çalışır. Telefonda yuvarlağa dokunarak kullanılır.
local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Text = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Text"))
local Sfx = require(script.Parent:WaitForChild("Sfx"))

local player = Players.LocalPlayer

local CREAM = Color3.fromRGB(230, 220, 203)
local GOLD = Color3.fromRGB(201, 185, 143)
local DOTS = 24
local RADIUS = 36

local Prompts = {}

local function keyText(prompt: ProximityPrompt, inputType: Enum.ProximityPromptInputType): string
	if inputType == Enum.ProximityPromptInputType.Touch then
		return "•"
	elseif inputType == Enum.ProximityPromptInputType.Gamepad then
		return (string.gsub(prompt.GamepadKeyCode.Name, "^Button", ""))
	end
	local name = prompt.KeyboardKeyCode.Name
	return if #name == 1 then name else string.sub(name, 1, 3)
end

local function build(prompt: ProximityPrompt, inputType: Enum.ProximityPromptInputType)
	local key = prompt:GetAttribute("TextKey")
	local actionText = if typeof(key) == "string" then Text.get(key) else prompt.ActionText

	local gui = Instance.new("BillboardGui")
	gui.Name = "Ward13Prompt"
	gui.AlwaysOnTop = true
	gui.Size = UDim2.fromOffset(110, 120)
	gui.Adornee = prompt.Parent :: Instance
	gui.ResetOnSpawn = false
	gui.Active = true

	local root = Instance.new("Frame")
	root.BackgroundTransparency = 1
	root.Size = UDim2.fromScale(1, 1)
	root.Parent = gui
	local scale = Instance.new("UIScale")
	scale.Scale = 0.6
	scale.Parent = root

	-- Yuvarlak
	local circle = Instance.new("TextButton")
	circle.Name = "Circle"
	circle.AutoButtonColor = false
	circle.Text = ""
	circle.AnchorPoint = Vector2.new(0.5, 0.5)
	circle.Position = UDim2.fromOffset(55, 44)
	circle.Size = UDim2.fromOffset(60, 60)
	circle.BackgroundColor3 = Color3.fromRGB(8, 8, 8)
	circle.BackgroundTransparency = 0.28
	circle.Parent = root
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(1, 0)
	corner.Parent = circle
	local stroke = Instance.new("UIStroke")
	stroke.Color = CREAM
	stroke.Transparency = 0.45
	stroke.Thickness = 2
	stroke.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	stroke.Parent = circle

	local keyLabel = Instance.new("TextLabel")
	keyLabel.BackgroundTransparency = 1
	keyLabel.Size = UDim2.fromScale(1, 1)
	keyLabel.Font = Enum.Font.GothamBold
	keyLabel.TextSize = 28
	keyLabel.TextColor3 = CREAM
	keyLabel.Text = keyText(prompt, inputType)
	keyLabel.Parent = circle

	-- İlerleme noktaları (sadece basılı tutulan işlerde görünür)
	local dots = {}
	for i = 1, DOTS do
		local angle = math.rad((i - 1) / DOTS * 360 - 90)
		local dot = Instance.new("Frame")
		dot.AnchorPoint = Vector2.new(0.5, 0.5)
		dot.Size = UDim2.fromOffset(4, 4)
		dot.Position = UDim2.fromOffset(55 + math.cos(angle) * RADIUS, 44 + math.sin(angle) * RADIUS)
		dot.BackgroundColor3 = GOLD
		dot.BackgroundTransparency = 0.85
		dot.BorderSizePixel = 0
		dot.Visible = prompt.HoldDuration > 0
		dot.Parent = root
		local dotCorner = Instance.new("UICorner")
		dotCorner.CornerRadius = UDim.new(1, 0)
		dotCorner.Parent = dot
		dots[i] = dot
	end

	local label = Instance.new("TextLabel")
	label.BackgroundTransparency = 1
	label.Position = UDim2.fromOffset(0, 86)
	label.Size = UDim2.new(1, 0, 0, 24)
	label.Font = Enum.Font.SpecialElite
	label.TextSize = 20
	label.TextColor3 = CREAM
	label.TextStrokeTransparency = 0.6
	label.Text = actionText
	label.Parent = root

	gui.Parent = player:WaitForChild("PlayerGui")
	TweenService:Create(scale, TweenInfo.new(0.15, Enum.EasingStyle.Back, Enum.EasingDirection.Out), { Scale = 1 }):Play()

	-- Basılı tutma ilerlemesi
	local holdStarted: number? = nil
	local connections = {}
	table.insert(connections, prompt.PromptButtonHoldBegan:Connect(function()
		holdStarted = os.clock()
	end))
	table.insert(connections, prompt.PromptButtonHoldEnded:Connect(function()
		holdStarted = nil
	end))
	table.insert(connections, prompt.Triggered:Connect(function()
		Sfx.play("PromptPress", 0.5)
		stroke.Transparency = 0
		stroke.Color = GOLD
		TweenService:Create(stroke, TweenInfo.new(0.35), { Transparency = 0.45, Color = CREAM }):Play()
	end))
	table.insert(connections, RunService.RenderStepped:Connect(function()
		if prompt.HoldDuration <= 0 then
			return
		end
		local progress = if holdStarted then math.clamp((os.clock() - holdStarted) / prompt.HoldDuration, 0, 1) else 0
		for i, dot in dots do
			dot.BackgroundTransparency = if progress >= i / DOTS then 0 else 0.85
		end
	end))

	-- Telefon ve fare: yuvarlağa basınca etkileşim başlar
	table.insert(connections, circle.InputBegan:Connect(function(input)
		if input.UserInputType == Enum.UserInputType.Touch or input.UserInputType == Enum.UserInputType.MouseButton1 then
			prompt:InputHoldBegin()
		end
	end))
	table.insert(connections, circle.InputEnded:Connect(function(input)
		if input.UserInputType == Enum.UserInputType.Touch or input.UserInputType == Enum.UserInputType.MouseButton1 then
			prompt:InputHoldEnd()
		end
	end))

	return function()
		for _, connection in connections do
			connection:Disconnect()
		end
		gui:Destroy()
	end
end

function Prompts.init()
	ProximityPromptService.PromptShown:Connect(function(prompt, inputType)
		if prompt.Style ~= Enum.ProximityPromptStyle.Custom then
			return
		end
		local cleanup: (() -> ())? = build(prompt, inputType)
		local hidden, destroying
		local function finish()
			hidden:Disconnect()
			destroying:Disconnect()
			if cleanup then
				cleanup()
				cleanup = nil
			end
		end
		hidden = prompt.PromptHidden:Connect(finish)
		destroying = prompt.Destroying:Connect(finish)
	end)
end

return Prompts
