-- Koşma (stamina) ve fener tuşları. Bilgisayar: Shift / F, kol: L3 / Y, telefon: ekrandaki düğmeler.
local ContextActionService = game:GetService("ContextActionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Remotes = require(Shared:WaitForChild("Remotes"))
local Text = require(Shared:WaitForChild("Text"))

local player = Players.LocalPlayer

local Controls = {
	stamina = Config.StaminaMax,
	sprinting = false,
	exhausted = false,
}

local sprintHeld = false
local NORMAL_FOV, SPRINT_FOV = 70, 78

local function step(dt: number)
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not humanoid or humanoid.Health <= 0 then
		Controls.sprinting = false
		return
	end

	local moving = humanoid.MoveDirection.Magnitude > 0.1
	local sprinting = sprintHeld and moving and not Controls.exhausted and Controls.stamina > 0
	if sprinting then
		Controls.stamina = math.max(0, Controls.stamina - Config.StaminaDrain * dt)
		if Controls.stamina <= 0 then
			Controls.exhausted = true
		end
	else
		Controls.stamina = math.min(Config.StaminaMax, Controls.stamina + Config.StaminaRegen * dt)
		if Controls.exhausted and Controls.stamina >= Config.StaminaRecover then
			Controls.exhausted = false
		end
	end
	Controls.sprinting = sprinting
	humanoid.WalkSpeed = if sprinting then Config.SprintSpeed else Config.WalkSpeed

	local camera = workspace.CurrentCamera
	local targetFov = if sprinting then SPRINT_FOV else NORMAL_FOV
	camera.FieldOfView += (targetFov - camera.FieldOfView) * math.min(1, dt * 8)
end

function Controls.init()
	ContextActionService:BindAction("Ward13Sprint", function(_, inputState)
		sprintHeld = inputState == Enum.UserInputState.Begin or inputState == Enum.UserInputState.Change
		return Enum.ContextActionResult.Sink
	end, true, Enum.KeyCode.LeftShift, Enum.KeyCode.RightShift, Enum.KeyCode.ButtonL3)
	ContextActionService:SetTitle("Ward13Sprint", Text.get("Sprint"))
	ContextActionService:SetPosition("Ward13Sprint", UDim2.new(1, -170, 1, -150))

	ContextActionService:BindAction("Ward13Flashlight", function(_, inputState)
		if inputState == Enum.UserInputState.Begin then
			Remotes.get("ToggleFlashlight"):FireServer()
		end
		return Enum.ContextActionResult.Sink
	end, true, Enum.KeyCode.F, Enum.KeyCode.ButtonY)
	ContextActionService:SetTitle("Ward13Flashlight", Text.get("Flashlight"))
	ContextActionService:SetPosition("Ward13Flashlight", UDim2.new(1, -170, 1, -220))

	player.CharacterAdded:Connect(function()
		Controls.stamina = Config.StaminaMax
		Controls.exhausted = false
	end)
	RunService.RenderStepped:Connect(step)
end

return Controls
