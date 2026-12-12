-- Dolaba saklanınca: kamera dolabın içinden, havalandırma aralıklarından dışarı bakar.
-- Fareyle (ya da sağ çubukla) biraz sağa sola bakılabilir. E / B / ekrandaki düğme: dolaptan çık.
local ContextActionService = game:GetService("ContextActionService")
local Players = game:GetService("Players")
local ProximityPromptService = game:GetService("ProximityPromptService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Remotes = require(Shared:WaitForChild("Remotes"))
local Text = require(Shared:WaitForChild("Text"))

local player = Players.LocalPlayer

local Hiding = {}

local MAX_YAW = math.rad(40)
local MAX_PITCH = math.rad(20)

local function buildOverlay(): ScreenGui
	local gui = Instance.new("ScreenGui")
	gui.Name = "Ward13Hiding"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 3
	gui.Enabled = false
	gui.Parent = player:WaitForChild("PlayerGui")

	-- Havalandırma çıtaları
	local slats = 9
	for i = 0, slats - 1 do
		local bar = Instance.new("Frame")
		bar.BorderSizePixel = 0
		bar.BackgroundColor3 = Color3.fromRGB(8, 9, 10)
		bar.Size = UDim2.fromScale(1, 0.075)
		bar.Position = UDim2.fromScale(0, i / slats)
		bar.Parent = gui
	end
	-- Kenarlar karanlık
	for _, spec in { { 0, 0, 0.18, 1, 0 }, { 0.82, 0, 0.18, 1, 180 } } do
		local f = Instance.new("Frame")
		f.BorderSizePixel = 0
		f.BackgroundColor3 = Color3.new(0, 0, 0)
		f.Position = UDim2.fromScale(spec[1], spec[2])
		f.Size = UDim2.fromScale(spec[3], spec[4])
		f.Parent = gui
		local g = Instance.new("UIGradient")
		g.Rotation = spec[5]
		g.Transparency = NumberSequence.new(0, 1)
		g.Parent = f
	end

	local hint = Instance.new("TextLabel")
	hint.BackgroundTransparency = 1
	hint.Font = Enum.Font.SpecialElite
	hint.TextColor3 = Color3.fromRGB(220, 210, 190)
	hint.TextStrokeTransparency = 0.4
	hint.TextSize = 22
	hint.AnchorPoint = Vector2.new(0.5, 1)
	hint.Position = UDim2.new(0.5, 0, 1, -40)
	hint.Size = UDim2.fromOffset(500, 60)
	hint.Text = `{Text.get("HidingHint")}\n[E] {Text.get("LeaveHide")}`
	hint.Parent = gui
	return gui
end

function Hiding.init()
	local overlay = buildOverlay()
	local hidingPart: BasePart? = nil
	local yaw, pitch = 0, 0
	local promptsWere = true

	local function leave(_, inputState)
		if inputState == Enum.UserInputState.Begin then
			Remotes.get("Hide"):FireServer()
		end
		return Enum.ContextActionResult.Sink
	end

	local function stop()
		if not hidingPart then
			return
		end
		hidingPart = nil
		overlay.Enabled = false
		RunService:UnbindFromRenderStep("Ward13Hiding")
		ContextActionService:UnbindAction("Ward13LeaveHide")
		ProximityPromptService.Enabled = promptsWere
		UserInputService.MouseBehavior = Enum.MouseBehavior.Default
		workspace.CurrentCamera.CameraType = Enum.CameraType.Custom
	end

	Remotes.get("Hide").OnClientEvent:Connect(function(on: boolean, part: BasePart?)
		if not on or not part then
			stop()
			return
		end
		hidingPart = part
		yaw, pitch = 0, 0
		overlay.Enabled = true
		promptsWere = ProximityPromptService.Enabled
		ProximityPromptService.Enabled = false
		ContextActionService:BindAction("Ward13LeaveHide", leave, true, Enum.KeyCode.E, Enum.KeyCode.ButtonB)
		ContextActionService:SetTitle("Ward13LeaveHide", Text.get("LeaveHide"))
		ContextActionService:SetPosition("Ward13LeaveHide", UDim2.new(1, -170, 1, -290))
		local camera = workspace.CurrentCamera
		camera.CameraType = Enum.CameraType.Scriptable

		RunService:BindToRenderStep("Ward13Hiding", Enum.RenderPriority.Camera.Value + 2, function(dt)
			local p = hidingPart
			if not p or not p.Parent then
				stop()
				return
			end
			UserInputService.MouseBehavior = Enum.MouseBehavior.LockCenter
			local delta = UserInputService:GetMouseDelta()
			yaw = math.clamp(yaw - delta.X * 0.004, -MAX_YAW, MAX_YAW)
			pitch = math.clamp(pitch - delta.Y * 0.004, -MAX_PITCH, MAX_PITCH)
			for _, state in UserInputService:GetGamepadState(Enum.UserInputType.Gamepad1) do
				if state.KeyCode == Enum.KeyCode.Thumbstick2 then
					yaw = math.clamp(yaw - state.Position.X * dt * 1.5, -MAX_YAW, MAX_YAW)
					pitch = math.clamp(pitch + state.Position.Y * dt * 1.0, -MAX_PITCH, MAX_PITCH)
				end
			end
			-- Nefes alırken hafif inip kalkma
			local breathe = math.sin(os.clock() * 1.6) * 0.04
			local eye = p.CFrame * CFrame.new(0, p.Size.Y / 2 - 2 + breathe, -p.Size.Z / 2 + 0.3)
			camera.CFrame = eye * CFrame.Angles(0, yaw, 0) * CFrame.Angles(pitch, 0, 0)
			camera.FieldOfView = 62
		end)
	end)

	player.CharacterAdded:Connect(stop)
end

return Hiding
