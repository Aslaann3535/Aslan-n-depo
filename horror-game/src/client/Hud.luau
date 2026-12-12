-- Ekran göstergeleri: sol altta can (3 kalp), nefes, pil ve ses; sol üstte takım arkadaşları.
-- Ses göstergesi: ne kadar gürültü yaptığını gösterir (yaratıklar sesle avlanır). Durmak sessiz, koşmak çok gürültülü.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local StarterGui = game:GetService("StarterGui")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Remotes = require(Shared:WaitForChild("Remotes"))
local Text = require(Shared:WaitForChild("Text"))

local Controls = require(script.Parent:WaitForChild("Controls"))

local player = Players.LocalPlayer

local HEART_ON = Color3.fromRGB(200, 35, 35)
local HEART_OFF = Color3.fromRGB(60, 50, 50)

local Hud = {}

local function label(parent: Instance, text: string, size: UDim2, position: UDim2): TextLabel
	local l = Instance.new("TextLabel")
	l.BackgroundTransparency = 1
	l.Font = Enum.Font.SpecialElite
	l.TextColor3 = Color3.fromRGB(220, 210, 190)
	l.TextStrokeTransparency = 0.6
	l.TextXAlignment = Enum.TextXAlignment.Left
	l.TextScaled = true
	l.Text = text
	l.Size = size
	l.Position = position
	l.Parent = parent
	return l
end

local function bar(parent: Instance, title: string, y: number, color: Color3): Frame
	label(parent, title, UDim2.fromOffset(90, 16), UDim2.fromOffset(0, y))
	local back = Instance.new("Frame")
	back.BackgroundColor3 = Color3.fromRGB(20, 20, 20)
	back.BackgroundTransparency = 0.3
	back.BorderSizePixel = 0
	back.Size = UDim2.fromOffset(150, 10)
	back.Position = UDim2.fromOffset(92, y + 3)
	back.Parent = parent
	local fill = Instance.new("Frame")
	fill.BackgroundColor3 = color
	fill.BorderSizePixel = 0
	fill.Size = UDim2.fromScale(1, 1)
	fill.Parent = back
	return fill
end

local function hearts(player: Player, health: number): string
	local max = player:GetAttribute("MaxHealth") or Config.MaxHealth
	local filled = math.clamp(math.ceil(health), 0, max)
	return string.rep("♥", filled) .. string.rep("·", max - filled)
end

function Hud.init()
	StarterGui:SetCoreGuiEnabled(Enum.CoreGuiType.Health, false)

	local gui = Instance.new("ScreenGui")
	gui.Name = "Ward13Hud"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.Parent = player:WaitForChild("PlayerGui")

	-- Sol alt
	local panel = Instance.new("Frame")
	panel.BackgroundTransparency = 1
	panel.Size = UDim2.fromOffset(250, 112)
	panel.Position = UDim2.new(0, 20, 1, -132)
	panel.Parent = gui

	local heartRow = {}
	for i = 1, Config.MaxHealth do
		local heart = Instance.new("TextLabel")
		heart.BackgroundTransparency = 1
		heart.Font = Enum.Font.GothamBold
		heart.Text = "♥"
		heart.TextScaled = true
		heart.TextColor3 = HEART_ON
		heart.Size = UDim2.fromOffset(28, 28)
		heart.Position = UDim2.fromOffset((i - 1) * 32, 0)
		heart.Parent = panel
		heartRow[i] = heart
	end
	local staminaFill = bar(panel, Text.get("Stamina"), 40, Color3.fromRGB(200, 200, 190))
	local batteryFill = bar(panel, Text.get("Battery"), 62, Color3.fromRGB(240, 200, 90))
	local noiseFill = bar(panel, Text.get("Noise"), 84, Color3.fromRGB(120, 200, 120))
	local noise = 0
	local spikeUntil = 0
	Remotes.get("Noise").OnClientEvent:Connect(function()
		spikeUntil = os.clock() + 1
	end)

	-- Sol üst: takım
	local team = Instance.new("Frame")
	team.BackgroundTransparency = 1
	team.Size = UDim2.fromOffset(240, 120)
	team.Position = UDim2.fromOffset(20, 60)
	team.Parent = gui
	local layout = Instance.new("UIListLayout")
	layout.Padding = UDim.new(0, 4)
	layout.Parent = team
	local teamTitle = label(team, Text.get("Team"), UDim2.fromOffset(240, 18), UDim2.new())
	teamTitle.LayoutOrder = 0
	local rows: { [Player]: TextLabel } = {}

	RunService.RenderStepped:Connect(function(dt)
		local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
		local health = if humanoid then humanoid.Health else 0
		local maxHealth = player:GetAttribute("MaxHealth") or Config.MaxHealth
		for i, heart in heartRow do
			heart.Visible = i <= maxHealth
			heart.TextColor3 = if health >= i - 0.01 then HEART_ON else HEART_OFF
		end
		staminaFill.Size = UDim2.fromScale(Controls.stamina / Config.StaminaMax, 1)
		staminaFill.BackgroundColor3 = if Controls.exhausted then Color3.fromRGB(150, 60, 60) else Color3.fromRGB(200, 200, 190)
		batteryFill.Size = UDim2.fromScale((player:GetAttribute("Battery") or 0) / Config.BatteryMax, 1)

		-- Ses: hıza göre (sunucudaki yaratıkların duyduğu eşiklerle aynı)
		local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
		local target = 0.03
		if root and not player:GetAttribute("Hiding") then
			local v = root.AssemblyLinearVelocity
			local speed = math.sqrt(v.X * v.X + v.Z * v.Z)
			if speed > 16 then
				target = 1
			elseif speed > 4 then
				target = 0.3
			end
		end
		if os.clock() < spikeUntil then
			target = 1
		end
		noise += (target - noise) * math.min(1, dt * (if target > noise then 12 else 3))
		noiseFill.Size = UDim2.fromScale(math.max(0.03, noise), 1)
		noiseFill.BackgroundColor3 = if noise > 0.6
			then Color3.fromRGB(220, 60, 50)
			elseif noise > 0.2 then Color3.fromRGB(230, 190, 70)
			else Color3.fromRGB(120, 200, 120)
	end)

	-- Üst orta: görev (hangi kanattayız, anahtar, sigortalar)
	local objective = Instance.new("Frame")
	objective.BackgroundColor3 = Color3.fromRGB(8, 8, 8)
	objective.BackgroundTransparency = 0.45
	objective.AnchorPoint = Vector2.new(0.5, 0)
	objective.Position = UDim2.new(0.5, 0, 0, 14)
	objective.Size = UDim2.fromOffset(380, 52)
	objective.Visible = false
	objective.Parent = gui
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, 8)
	corner.Parent = objective
	local wingLine = label(objective, "", UDim2.new(1, -20, 0, 22), UDim2.fromOffset(10, 4))
	wingLine.TextXAlignment = Enum.TextXAlignment.Center
	wingLine.TextColor3 = Color3.fromRGB(201, 185, 143)
	local taskLine = label(objective, "", UDim2.new(1, -20, 0, 18), UDim2.fromOffset(10, 28))
	taskLine.TextXAlignment = Enum.TextXAlignment.Center

	local function updateObjective()
		local wing = player:GetAttribute("MapWing")
		if not player:GetAttribute("InGame") or typeof(wing) ~= "number" then
			objective.Visible = false
			return
		end
		objective.Visible = true
		local count = player:GetAttribute("MapWingCount") or 5
		local nameKey = player:GetAttribute("MapWingName")
		local name = if typeof(nameKey) == "string" then Text.get(nameKey) else ""
		if wing > count then
			wingLine.Text = name
			taskLine.Text = Text.get("ObjEscape")
			return
		end
		wingLine.Text = `{Text.get("WingLabel")} {wing}/{count} · {name}`
		local needed = player:GetAttribute("MapFusesNeeded") or 0
		if player:GetAttribute("MapKey") then
			taskLine.Text = Text.get("ObjKeyFound")
		elseif (player:GetAttribute("MapLeversNeeded") or 0) > 0 then
			taskLine.Text = string.format(Text.get("ObjBoss"), `{player:GetAttribute("MapLevers") or 0}/{player:GetAttribute("MapLeversNeeded")}`)
		elseif needed > 0 then
			local text = string.format(Text.get("ObjFuses"), `{player:GetAttribute("MapFusesInserted") or 0}/{needed}`)
			local held = player:GetAttribute("MapFusesHeld") or 0
			if held > 0 then
				text ..= " · " .. string.format(Text.get("ObjFusesHeld"), tostring(held))
			end
			taskLine.Text = text
		else
			taskLine.Text = Text.get("ObjFindKey")
		end
	end
	for _, name in { "InGame", "MapWing", "MapWingName", "MapKey", "MapFusesNeeded", "MapFusesInserted", "MapFusesHeld", "MapLeversNeeded", "MapLevers" } do
		player:GetAttributeChangedSignal(name):Connect(updateObjective)
	end
	updateObjective()

	-- Takım listesi yarım saniyede bir güncellenir.
	task.spawn(function()
		while true do
			local inGame = player:GetAttribute("InGame") == true
			local seen = {}
			for _, other in Players:GetPlayers() do
				if other ~= player and inGame and other:GetAttribute("InGame") then
					seen[other] = true
					local row = rows[other]
					if not row then
						row = label(team, "", UDim2.fromOffset(240, 20), UDim2.new())
						row.LayoutOrder = 1
						rows[other] = row
					end
					local h = other.Character and other.Character:FindFirstChildOfClass("Humanoid")
					row.Text = `{other.DisplayName}  {hearts(other, if h then h.Health else 0)}`
				end
			end
			for other, row in rows do
				if not seen[other] then
					row:Destroy()
					rows[other] = nil
				end
			end
			teamTitle.Visible = next(rows) ~= nil
			task.wait(0.5)
		end
	end)
end

return Hud
