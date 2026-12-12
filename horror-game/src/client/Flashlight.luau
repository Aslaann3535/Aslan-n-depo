-- Kendi fenerin: ışık elindeki fenerden çıkar ve kameranın baktığı yere döner.
-- Birinci şahısta (tam yakınlaşınca) ekranın sağ altında elinde bir el feneri görünür.
-- Başkaları senin fenerini sunucudaki el feneri ışığından görür; sen o ışığı kendinde kısarsın, iki ışık üst üste binmesin diye.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local FlashlightModel = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("FlashlightModel"))

local player = Players.LocalPlayer

local Flashlight = {}

-- Birinci şahıs görünümündeki fenerin kameraya göre yeri (sağ alt, hafif içe dönük)
local VIEW_OFFSET = CFrame.new(0.75, -0.7, -1.55) * CFrame.Angles(math.rad(3), math.rad(7), 0)
local LOW_BATTERY = 12

function Flashlight.init()
	local camera = workspace.CurrentCamera

	local holder = Instance.new("Part")
	holder.Name = "LocalFlashlight"
	holder.Anchored = true
	holder.CanCollide = false
	holder.CanQuery = false
	holder.CanTouch = false
	holder.CastShadow = false
	holder.Transparency = 1
	holder.Size = Vector3.new(0.2, 0.2, 0.2)
	holder.Parent = camera

	local light = FlashlightModel.makeLight(holder)
	-- Fenerin etrafa saçtığı hafif ışık: sadece önü değil, yakın çevre de biraz görünsün
	local spill = Instance.new("PointLight")
	spill.Range = 10
	spill.Brightness = 0.45
	spill.Shadows = false
	spill.Color = FlashlightModel.Color
	spill.Enabled = false
	spill.Parent = holder

	-- Birinci şahıs el feneri (sadece sende görünür)
	local viewModel = FlashlightModel.new()
	viewModel.Name = "ViewFlashlight"
	for _, d in viewModel:GetDescendants() do
		if d:IsA("BasePart") then
			d.Anchored = true
		end
	end

	local bobTime = 0
	local dipUntil = 0
	local lensOn: boolean? = nil

	RunService.RenderStepped:Connect(function(dt)
		camera = workspace.CurrentCamera
		local character = player.Character
		local head = character and character:FindFirstChild("Head") :: BasePart?
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if not head or not humanoid or humanoid.Health <= 0 or player:GetAttribute("Hiding") then
			light.Enabled = false
			spill.Enabled = false
			viewModel.Parent = nil
			return
		end

		local on = player:GetAttribute("FlashlightOn") == true
		local handModel = character:FindFirstChild("HandFlashlight") :: Model?
		local handPoint = handModel and handModel:FindFirstChild("LightPoint") :: BasePart?
		if handPoint then
			local serverLight = handPoint:FindFirstChild("Flashlight") :: SpotLight?
			if serverLight and serverLight.Brightness ~= 0 then
				serverLight.Brightness = 0
			end
		end

		local camCF = camera.CFrame
		local look = camCF.LookVector
		local firstPerson = (camCF.Position - head.Position).Magnitude < 1.2

		-- Elindeki fener birinci şahısta zaten gizlenir; garanti olsun diye biz de gizleriz.
		if handModel then
			local hide = if firstPerson then 1 else 0
			for _, d in handModel:GetDescendants() do
				if d:IsA("BasePart") then
					d.LocalTransparencyModifier = hide
				end
			end
		end

		local origin: Vector3
		if firstPerson then
			-- Yürürken fener hafifçe sallanır
			local speed = (head.AssemblyLinearVelocity * Vector3.new(1, 0, 1)).Magnitude
			local moving = math.clamp(speed / 16, 0, 1.3)
			bobTime += dt * (4 + speed * 0.45)
			local bob = CFrame.new(math.sin(bobTime) * 0.035 * moving, math.abs(math.cos(bobTime)) * 0.045 * moving, 0)
			viewModel:PivotTo(camCF * VIEW_OFFSET * bob)
			viewModel.Parent = camera
			local point = viewModel:FindFirstChild("LightPoint") :: BasePart
			origin = point.Position
		else
			viewModel.Parent = nil
			if handPoint then
				origin = handPoint.Position
			else
				origin = head.Position + look * 1.2
			end
		end

		-- Işık kameranın baktığı noktaya gider (üçüncü şahısta elden çıksa bile ortaya bakar)
		local target = camCF.Position + look * 60
		local dir = target - origin
		if dir.Magnitude < 1 then
			dir = look
		end
		holder.CFrame = CFrame.lookAt(origin, origin + dir.Unit)

		-- Pil azalınca fener titrer
		local brightness = FlashlightModel.Brightness
		local battery = player:GetAttribute("Battery") or 100
		if on and battery < LOW_BATTERY then
			local now = os.clock()
			if now > dipUntil and math.random() < dt * (2 + (LOW_BATTERY - battery) * 0.4) then
				dipUntil = now + 0.05 + math.random() * 0.12
			end
			if now < dipUntil then
				brightness *= 0.12
			end
		end
		light.Brightness = brightness
		light.Enabled = on
		spill.Enabled = on
		spill.Brightness = 0.45 * brightness / FlashlightModel.Brightness

		if lensOn ~= on then
			lensOn = on
			FlashlightModel.setLens(viewModel, on)
		end
	end)
end

return Flashlight
