-- Yaratıkların istemci tarafı:
--  * Yürüme hareketi: uzuvları (Motor6D) hızlarına göre sallar; gezginin başı ara sıra seğirir, dururken etrafı dinler.
--  * Adım sesleri: her adımda yaratığın içindeki "Step" sesi çalar.
--  * Korku: yaratık yaklaştıkça ekranın kenarları kızarır ve kamera titrer.
--  * Yakalanma: kamera yaratığın yüzüne döner, ekran kızarır (jumpscare).
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Remotes = require(Shared:WaitForChild("Remotes"))

local Sfx = require(script.Parent:WaitForChild("Sfx"))

local player = Players.LocalPlayer

local Creatures = {}

type Anim = {
	model: Model,
	root: BasePart,
	kind: string,
	joints: { [string]: Motor6D },
	last: Vector3?,
	speed: number,
	phase: number,
	stepSign: number,
	twitchUntil: number,
	nextTwitch: number,
	twitch: CFrame,
}

local anims: { [Model]: Anim } = {}
local scaring = false

local function track(model: Instance)
	if not model:IsA("Model") or anims[model] then
		return
	end
	local root = model:WaitForChild("Root", 5) :: BasePart?
	if not root or not model.Parent then
		return
	end
	local joints = {}
	for _, d in model:GetDescendants() do
		if d:IsA("Motor6D") then
			joints[d.Name] = d
		end
	end
	anims[model] = {
		model = model,
		root = root,
		kind = model:GetAttribute("Kind") or "hunter",
		joints = joints,
		last = nil,
		speed = 0,
		phase = 0,
		stepSign = 1,
		twitchUntil = 0,
		nextTwitch = os.clock() + math.random() * 3,
		twitch = CFrame.new(),
	}
end

local function set(a: Anim, name: string, cf: CFrame)
	local joint = a.joints[name]
	if joint then
		joint.Transform = cf
	end
end

local function animate(a: Anim, dt: number, now: number)
	local pos = a.root.Position
	if a.last and dt > 0 then
		local delta = pos - a.last
		local speed = math.sqrt(delta.X * delta.X + delta.Z * delta.Z) / dt
		a.speed += (speed - a.speed) * math.min(1, dt * 8)
	end
	a.last = pos
	if a.model:GetAttribute("Stunned") then
		return
	end

	local boss = a.kind == "boss"
	local moving = math.clamp(a.speed / 10, 0, 1.4)
	a.phase += dt * ((if boss then 1.6 else 2) + a.speed * (if boss then 0.4 else 0.55))
	local swing = math.sin(a.phase)

	-- Adım sesi: bacak her yön değiştirdiğinde
	local sign = if swing >= 0 then 1 else -1
	if sign ~= a.stepSign then
		a.stepSign = sign
		if a.speed > 1.5 then
			local step = a.root:FindFirstChild("Step")
			if step and step:IsA("Sound") then
				step:Play()
			end
		end
	end

	local legAmp = if boss then 22 else 32
	set(a, "LeftHip", CFrame.Angles(math.rad(swing * legAmp * moving), 0, 0))
	set(a, "RightHip", CFrame.Angles(math.rad(-swing * legAmp * moving), 0, 0))

	local idle = math.sin(now * 1.3)
	if boss then
		set(a, "LeftShoulder", CFrame.Angles(math.rad(-swing * 18 * moving + idle * 3), 0, 0))
		set(a, "RightShoulder", CFrame.Angles(math.rad(swing * 18 * moving - 10 + idle * 3), 0, 0))
		set(a, "Waist", CFrame.Angles(math.rad(-8 - moving * 4), math.sin(a.phase) * 0.05, 0))
		set(a, "Neck", CFrame.Angles(math.rad(-6 + math.sin(now * 0.6) * 4), math.sin(now * 0.4) * 0.3, 0))
		return
	end

	-- Gezgin: kambur, sarkık uzun kollar; koşarken kolları öne uzanır
	local reach = math.clamp((a.speed - 11) / 3, 0, 1)
	set(a, "LeftShoulder", CFrame.Angles(math.rad(-swing * 15 * moving + idle * 4 - reach * 60), 0, math.rad(-4)))
	set(a, "RightShoulder", CFrame.Angles(math.rad(swing * 15 * moving - idle * 4 - reach * 60), 0, math.rad(4)))
	set(a, "Waist", CFrame.Angles(math.rad(-18 - moving * 6), math.sin(a.phase) * 0.06, math.sin(now * 0.9) * 0.04))

	-- Baş: ara sıra seğirir; dururken yavaşça sağa sola dönüp dinler
	if now > a.nextTwitch then
		a.nextTwitch = now + 1.5 + math.random() * 3.5
		a.twitchUntil = now + 0.12 + math.random() * 0.3
		a.twitch = CFrame.Angles(math.rad((math.random() - 0.5) * 30), math.rad((math.random() - 0.5) * 70), math.rad((math.random() - 0.5) * 70))
	end
	local listen = CFrame.Angles(math.rad(12), math.sin(now * 0.7) * 0.5 * (1 - math.min(1, moving)), math.rad(math.sin(now * 0.5) * 12))
	set(a, "Neck", if now < a.twitchUntil then a.twitch else listen)
end

-- Ekranın kızaran kenarları
local function buildFearGui(): (ScreenGui, { Frame }, Frame)
	local gui = Instance.new("ScreenGui")
	gui.Name = "Ward13Fear"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 4
	gui.Parent = player:WaitForChild("PlayerGui")

	local edges = {}
	local specs = {
		{ size = UDim2.fromScale(1, 0.3), pos = UDim2.fromScale(0, 0), rot = 90 },
		{ size = UDim2.fromScale(1, 0.3), pos = UDim2.fromScale(0, 0.7), rot = -90 },
		{ size = UDim2.fromScale(0.25, 1), pos = UDim2.fromScale(0, 0), rot = 0 },
		{ size = UDim2.fromScale(0.25, 1), pos = UDim2.fromScale(0.75, 0), rot = 180 },
	}
	for _, spec in specs do
		local f = Instance.new("Frame")
		f.BorderSizePixel = 0
		f.BackgroundColor3 = Color3.fromRGB(120, 0, 0)
		f.BackgroundTransparency = 1
		f.Size = spec.size
		f.Position = spec.pos
		f.Parent = gui
		local g = Instance.new("UIGradient")
		g.Rotation = spec.rot
		g.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0),
			NumberSequenceKeypoint.new(1, 1),
		})
		g.Parent = f
		table.insert(edges, f)
	end

	local flash = Instance.new("Frame")
	flash.BorderSizePixel = 0
	flash.BackgroundColor3 = Color3.fromRGB(150, 0, 0)
	flash.BackgroundTransparency = 1
	flash.Size = UDim2.fromScale(1, 1)
	flash.Parent = gui
	return gui, edges, flash
end

local function jumpscare(model: Model?, flash: Frame)
	if scaring then
		return
	end
	scaring = true
	local camera = workspace.CurrentCamera
	local fov = camera.FieldOfView
	local head = model and model:FindFirstChild("Head") :: BasePart?
	Sfx.play("Jumpscare", 1)
	flash.BackgroundTransparency = 0.25
	TweenService:Create(flash, TweenInfo.new(1.1), { BackgroundTransparency = 1 }):Play()
	if head then
		camera.CameraType = Enum.CameraType.Scriptable
	end
	local start = os.clock()
	local connection
	connection = RunService.RenderStepped:Connect(function()
		local t = os.clock() - start
		if t > 0.9 or not head or not head.Parent then
			connection:Disconnect()
			if head then
				camera.CameraType = Enum.CameraType.Custom
			end
			camera.FieldOfView = fov
			scaring = false
			return
		end
		local shake = CFrame.Angles((math.random() - 0.5) * 0.08, (math.random() - 0.5) * 0.08, (math.random() - 0.5) * 0.08)
		local face = head.Position + head.CFrame.LookVector * (2.6 - t * 0.8) + Vector3.new(0, -0.2, 0)
		camera.CFrame = CFrame.lookAt(face, head.Position) * shake
		camera.FieldOfView = 55
	end)
end

function Creatures.init()
	local _, edges, flash = buildFearGui()

	for _, model in CollectionService:GetTagged("Creature") do
		task.spawn(track, model)
	end
	CollectionService:GetInstanceAddedSignal("Creature"):Connect(function(model)
		task.spawn(track, model)
	end)
	CollectionService:GetInstanceRemovedSignal("Creature"):Connect(function(model)
		anims[model :: Model] = nil
	end)

	Remotes.get("Caught").OnClientEvent:Connect(function(model)
		jumpscare(model, flash)
	end)

	-- Kalp atışı sesi (ses yüklenince çalar)
	local heartbeat: Sound? = nil
	if Config.Sounds.Heartbeat ~= "" then
		local s = Instance.new("Sound")
		s.SoundId = Config.Sounds.Heartbeat
		s.Looped = true
		s.Volume = 0
		s.Parent = SoundService
		s:Play()
		heartbeat = s
	end

	local fear = 0
	RunService:BindToRenderStep("Ward13Creatures", Enum.RenderPriority.Camera.Value + 1, function(dt)
		local now = os.clock()
		local character = player.Character
		local myRoot = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
		local nearest = math.huge
		for model, a in anims do
			if not model.Parent then
				anims[model] = nil
				continue
			end
			animate(a, dt, now)
			if myRoot and not model:GetAttribute("Stunned") then
				nearest = math.min(nearest, (a.root.Position - myRoot.Position).Magnitude)
			end
		end

		-- Yaklaştıkça korku: 40 birimde başlar, 6 birimde en yüksek
		local target = math.clamp(1 - (nearest - 6) / 34, 0, 1)
		fear += (target - fear) * math.min(1, dt * 3)
		for _, edge in edges do
			edge.BackgroundTransparency = 1 - fear * 0.6
		end
		if heartbeat then
			heartbeat.Volume = fear * 1.2
			heartbeat.PlaybackSpeed = 0.9 + fear * 0.5
		end
		if fear > 0.35 and not scaring then
			local k = (fear - 0.35) * 0.012
			local camera = workspace.CurrentCamera
			camera.CFrame *= CFrame.Angles((math.random() - 0.5) * k, (math.random() - 0.5) * k, 0)
		end
	end)
end

return Creatures
