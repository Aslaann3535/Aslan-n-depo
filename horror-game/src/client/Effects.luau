-- Görsel efektler: asansör iniş kararması, ekran yazıları, titreyen lambalar, kapı yazılarının dili.
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Remotes = require(Shared:WaitForChild("Remotes"))
local Text = require(Shared:WaitForChild("Text"))

local player = Players.LocalPlayer

local Effects = {}

local fade: Frame
local caption: TextLabel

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

local function playElevator()
	TweenService:Create(fade, TweenInfo.new(1), { BackgroundTransparency = 0 }):Play()
	showCaption(Text.get("ElevatorDown"), 2.8)

	-- Asansör sarsıntısı
	local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
	local started = os.clock()
	while os.clock() - started < 3 do
		if humanoid then
			humanoid.CameraOffset = Vector3.new(math.random() - 0.5, math.random() - 0.5, 0) * 0.25
		end
		task.wait(0.03)
	end
	if humanoid then
		humanoid.CameraOffset = Vector3.zero
	end
	TweenService:Create(fade, TweenInfo.new(1.2), { BackgroundTransparency = 1 }):Play()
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
	local gui = Instance.new("ScreenGui")
	gui.Name = "Ward13Effects"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 10
	gui.Parent = player:WaitForChild("PlayerGui")

	fade = Instance.new("Frame")
	fade.BackgroundColor3 = Color3.new(0, 0, 0)
	fade.BackgroundTransparency = 1
	fade.BorderSizePixel = 0
	fade.Size = UDim2.fromScale(1, 1)
	fade.Parent = gui

	caption = Instance.new("TextLabel")
	caption.BackgroundTransparency = 1
	caption.Font = Enum.Font.SpecialElite
	caption.TextColor3 = Color3.fromRGB(220, 200, 180)
	caption.TextStrokeTransparency = 0.5
	caption.TextScaled = true
	caption.TextTransparency = 1
	caption.Size = UDim2.new(0.6, 0, 0, 40)
	caption.Position = UDim2.fromScale(0.2, 0.45)
	caption.Text = ""
	caption.Parent = gui

	Remotes.get("Elevator").OnClientEvent:Connect(playElevator)
	Remotes.get("Notify").OnClientEvent:Connect(function(key: string)
		showCaption(Text.get(key), 4)
	end)

	-- Sunucu kapı yazılarını İngilizce kurar; oyuncunun diline burada çevrilir.
	ProximityPromptService.PromptShown:Connect(function(prompt)
		local key = prompt:GetAttribute("TextKey")
		if typeof(key) == "string" then
			prompt.ActionText = Text.get(key)
		end
	end)

	startFlicker()
end

return Effects
