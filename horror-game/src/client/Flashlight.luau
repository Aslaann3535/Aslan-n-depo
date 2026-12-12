-- Kendi fenerin: kameranın baktığı yöne döner (sunucudaki baş ışığı sadece düz ileri bakar).
-- Başkaları senin fenerini sunucudaki baş ışığından görür; sen o ışığı kendinde kısarsın, iki ışık üst üste binmesin diye.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local player = Players.LocalPlayer

local Flashlight = {}

function Flashlight.init()
	local holder = Instance.new("Part")
	holder.Name = "LocalFlashlight"
	holder.Anchored = true
	holder.CanCollide = false
	holder.CanQuery = false
	holder.CanTouch = false
	holder.CastShadow = false
	holder.Transparency = 1
	holder.Size = Vector3.new(0.2, 0.2, 0.2)
	holder.Parent = workspace.CurrentCamera

	local light = Instance.new("SpotLight")
	light.Face = Enum.NormalId.Front
	light.Range = 45
	light.Angle = 50
	light.Brightness = 2.5
	light.Shadows = true
	light.Color = Color3.fromRGB(255, 244, 214)
	light.Enabled = false
	light.Parent = holder

	RunService.RenderStepped:Connect(function()
		local character = player.Character
		local head = character and character:FindFirstChild("Head") :: BasePart?
		if not head then
			light.Enabled = false
			return
		end
		local serverLight = head:FindFirstChild("Flashlight") :: SpotLight?
		if serverLight and serverLight.Brightness ~= 0 then
			serverLight.Brightness = 0
		end
		local look = workspace.CurrentCamera.CFrame.LookVector
		local origin = head.Position + look * 1.2
		holder.CFrame = CFrame.lookAt(origin, origin + look)
		light.Enabled = player:GetAttribute("FlashlightOn") == true
	end)
end

return Flashlight
