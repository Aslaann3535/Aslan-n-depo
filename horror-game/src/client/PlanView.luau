-- Kat planı ekranı: duvardaki plana "İncele" deyince kanadın haritası açılır.
-- Koridorlar, odalar, giriş, çıkış kapısı ve "Buradasınız" işareti görünür; anahtarın yeri yazmaz.
-- Kapatmak için KAPAT, E/Esc/B tuşu ya da yürüyüp uzaklaşmak yeter.
local ContextActionService = game:GetService("ContextActionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Remotes = require(Shared:WaitForChild("Remotes"))
local Text = require(Shared:WaitForChild("Text"))

local player = Players.LocalPlayer

local PAPER = Color3.fromRGB(196, 186, 160)
local INK = Color3.fromRGB(40, 36, 30)
local ROOM = Color3.fromRGB(150, 138, 112)
local CORRIDOR = Color3.fromRGB(225, 216, 190)
local RED = Color3.fromRGB(170, 40, 32)
local GREEN = Color3.fromRGB(50, 120, 60)
local GOLD = Color3.fromRGB(150, 110, 30)

local MAP_W, MAP_H = 560, 430

local PlanView = {}

local gui: ScreenGui
local panel: Frame
local title: TextLabel
local canvas: Frame
local openedAt: Vector3? = nil
local watcher: RBXScriptConnection? = nil

local function close()
	panel.Visible = false
	openedAt = nil
	if watcher then
		watcher:Disconnect()
		watcher = nil
	end
	ContextActionService:UnbindAction("Ward13ClosePlan")
end

local function rect(parent: Instance, x: number, y: number, w: number, h: number, color: Color3, z: number): Frame
	local f = Instance.new("Frame")
	f.BorderSizePixel = 0
	f.BackgroundColor3 = color
	f.Position = UDim2.fromOffset(x, y)
	f.Size = UDim2.fromOffset(math.max(1, w), math.max(1, h))
	f.ZIndex = z
	f.Parent = parent
	return f
end

local function marker(parent: Instance, x: number, y: number, color: Color3, text: string, pulse: boolean)
	local dot = rect(parent, x - 6, y - 6, 12, 12, color, 6)
	local c = Instance.new("UICorner")
	c.CornerRadius = UDim.new(1, 0)
	c.Parent = dot
	local l = Instance.new("TextLabel")
	l.BackgroundTransparency = 1
	l.Font = Enum.Font.SpecialElite
	l.TextSize = 15
	l.TextColor3 = color
	l.TextStrokeColor3 = PAPER
	l.TextStrokeTransparency = 0.2
	l.Text = text
	l.Size = UDim2.fromOffset(140, 18)
	l.Position = UDim2.fromOffset(x - 70, y + 7)
	l.ZIndex = 7
	l.Parent = parent
	if pulse then
		TweenService:Create(dot, TweenInfo.new(0.6, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true), { BackgroundTransparency = 0.7 }):Play()
	end
end

local function show(data: any)
	if typeof(data) ~= "table" then
		return
	end
	for _, child in canvas:GetChildren() do
		child:Destroy()
	end
	local b = data.bounds
	local bw, bh = b[3] - b[1], b[4] - b[2]
	local scale = math.min(MAP_W / bw, MAP_H / bh)
	local ox = (MAP_W - bw * scale) / 2
	local oy = (MAP_H - bh * scale) / 2
	-- Düzen koordinatı -> ekran (ileri yön yukarı)
	local function sx(x: number): number
		return ox + (x - b[1]) * scale
	end
	local function sy(y: number): number
		return oy + (b[4] - y) * scale
	end

	rect(canvas, sx(b[1]), sy(b[4]), bw * scale, bh * scale, INK, 1)
	for _, c in data.corridors do
		rect(canvas, sx(c[1]), sy(c[4]), (c[3] - c[1]) * scale, (c[4] - c[2]) * scale, CORRIDOR, 2)
	end
	for _, r in data.rooms do
		local inset = 1.2
		local f = rect(canvas, sx(r[1]) + inset, sy(r[4]) + inset, (r[3] - r[1]) * scale - inset * 2, (r[4] - r[2]) * scale - inset * 2, if r[5] then Color3.fromRGB(150, 90, 80) else ROOM, 3)
		if r[5] then
			local l = Instance.new("TextLabel")
			l.BackgroundTransparency = 1
			l.Font = Enum.Font.SpecialElite
			l.TextScaled = true
			l.TextColor3 = RED
			l.Text = "! " .. Text.get("PlanBoss")
			l.Size = UDim2.fromScale(0.9, 0.3)
			l.Position = UDim2.fromScale(0.05, 0.35)
			l.ZIndex = 4
			l.Parent = f
		end
	end
	marker(canvas, sx(data.entrance[1]), sy(data.entrance[2]), GREEN, Text.get("PlanEntrance"), false)
	marker(canvas, sx(data.gate[1]), sy(data.gate[2]), GOLD, Text.get("PlanGate"), false)
	marker(canvas, sx(data.you[1]), sy(data.you[2]), RED, Text.get("YouAreHere"), true)

	local nameKey = if typeof(data.nameKey) == "string" then data.nameKey else ""
	title.Text = `{Text.get("FloorPlan")} · {data.letter} · {Text.get(nameKey)}`

	panel.Visible = true
	local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
	openedAt = if root then root.Position else nil
	if watcher then
		watcher:Disconnect()
	end
	watcher = RunService.Heartbeat:Connect(function()
		local current = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
		if not openedAt or not current or (current.Position - openedAt).Magnitude > 9 then
			close()
		end
	end)
	ContextActionService:BindActionAtPriority("Ward13ClosePlan", function(_, state)
		if state == Enum.UserInputState.Begin then
			close()
		end
		return Enum.ContextActionResult.Sink
	end, false, Enum.ContextActionPriority.High.Value, Enum.KeyCode.E, Enum.KeyCode.Escape, Enum.KeyCode.ButtonB)
end

function PlanView.init()
	gui = Instance.new("ScreenGui")
	gui.Name = "Ward13Plan"
	gui.ResetOnSpawn = false
	gui.DisplayOrder = 8
	gui.Parent = player:WaitForChild("PlayerGui")

	panel = Instance.new("Frame")
	panel.AnchorPoint = Vector2.new(0.5, 0.5)
	panel.Position = UDim2.fromScale(0.5, 0.5)
	panel.Size = UDim2.fromOffset(MAP_W + 40, MAP_H + 100)
	panel.BackgroundColor3 = PAPER
	panel.Visible = false
	panel.Parent = gui
	local c = Instance.new("UICorner")
	c.CornerRadius = UDim.new(0, 6)
	c.Parent = panel
	local scale = Instance.new("UIScale")
	scale.Parent = panel
	local function fit()
		local camera = Workspace.CurrentCamera
		if camera then
			local v = camera.ViewportSize
			scale.Scale = math.clamp(math.min(v.X / (MAP_W + 80), v.Y / (MAP_H + 160)), 0.45, 1.3)
		end
	end
	fit()
	if Workspace.CurrentCamera then
		Workspace.CurrentCamera:GetPropertyChangedSignal("ViewportSize"):Connect(fit)
	end

	title = Instance.new("TextLabel")
	title.BackgroundTransparency = 1
	title.Font = Enum.Font.SpecialElite
	title.TextSize = 26
	title.TextColor3 = INK
	title.Position = UDim2.fromOffset(20, 10)
	title.Size = UDim2.new(1, -40, 0, 34)
	title.Parent = panel

	canvas = Instance.new("Frame")
	canvas.BackgroundTransparency = 1
	canvas.ClipsDescendants = true
	canvas.Position = UDim2.fromOffset(20, 50)
	canvas.Size = UDim2.fromOffset(MAP_W, MAP_H)
	canvas.Parent = panel

	local closeButton = Instance.new("TextButton")
	closeButton.AnchorPoint = Vector2.new(0.5, 1)
	closeButton.Position = UDim2.new(0.5, 0, 1, -10)
	closeButton.Size = UDim2.fromOffset(160, 34)
	closeButton.BackgroundColor3 = INK
	closeButton.Font = Enum.Font.GothamBold
	closeButton.TextSize = 16
	closeButton.TextColor3 = PAPER
	closeButton.Text = Text.get("Close")
	closeButton.Parent = panel
	local bc = Instance.new("UICorner")
	bc.CornerRadius = UDim.new(0, 6)
	bc.Parent = closeButton
	closeButton.Activated:Connect(close)

	Remotes.get("ShowPlan").OnClientEvent:Connect(show)
	player:GetAttributeChangedSignal("InGame"):Connect(function()
		if not player:GetAttribute("InGame") then
			close()
		end
	end)
end

return PlanView
