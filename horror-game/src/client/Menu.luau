-- Lobi menüsü: OYNA -> harita ve zorluk seç -> ODA KUR.
-- Oda paneli: üyeler, hazır durumu, lobideki oyuncuları davet, BAŞLAT (kurucu), ODADAN ÇIK.
-- Davet gelince ekranın üstünde KABUL ET / REDDET kutusu çıkar. Oyundayken menü gizlenir.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Maps = require(Shared:WaitForChild("Maps"))
local Remotes = require(Shared:WaitForChild("Remotes"))
local Text = require(Shared:WaitForChild("Text"))
local Sfx = require(script.Parent:WaitForChild("Sfx"))

local player = Players.LocalPlayer

local BG = Color3.fromRGB(10, 10, 10)
local CARD = Color3.fromRGB(22, 21, 20)
local CREAM = Color3.fromRGB(230, 220, 203)
local DIM = Color3.fromRGB(130, 124, 115)
local GOLD = Color3.fromRGB(201, 185, 143)
local RED = Color3.fromRGB(170, 50, 42)
local GREEN = Color3.fromRGB(120, 170, 110)

local TITLE_FONT = Enum.Font.SpecialElite
local BODY_FONT = Enum.Font.GothamMedium
local BOLD_FONT = Enum.Font.GothamBold

local Menu = {}

type PartyMember = { userId: number, name: string, ready: boolean, host: boolean }
type PartyState = {
	id: string,
	hostUserId: number,
	mapId: string,
	difficulty: string,
	state: string,
	members: { PartyMember },
	invited: { number },
}

local party: PartyState? = nil
local selectedMap = "hospital"
local selectedDifficulty = "normal"

local gui: ScreenGui
local playButton: TextButton
local mapPanel: Frame
local mapConfirm: TextButton
local partyPanel: Frame
local partyContent: Frame
local invitePopup: Frame
local inviteText: TextLabel
local pendingInvite: string? = nil
local refreshMapPanel: () -> ()

---------------------------------------------------------------------------
-- Küçük arayüz yardımcıları
---------------------------------------------------------------------------

local function corner(parent: Instance, radius: number)
	local c = Instance.new("UICorner")
	c.CornerRadius = UDim.new(0, radius)
	c.Parent = parent
end

local function stroke(parent: Instance, color: Color3, transparency: number, thickness: number?): UIStroke
	local s = Instance.new("UIStroke")
	s.Color = color
	s.Transparency = transparency
	s.Thickness = thickness or 1
	s.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	s.Parent = parent
	return s
end

local function label(parent: Instance, text: string, props: { [string]: any }?): TextLabel
	local l = Instance.new("TextLabel")
	l.BackgroundTransparency = 1
	l.Font = BODY_FONT
	l.TextColor3 = CREAM
	l.TextSize = 16
	l.Text = text
	l.TextXAlignment = Enum.TextXAlignment.Left
	for key, value in props or {} do
		(l :: any)[key] = value
	end
	l.Parent = parent
	return l
end

local function button(parent: Instance, text: string, props: { [string]: any }?, onClick: () -> ()): TextButton
	local b = Instance.new("TextButton")
	b.AutoButtonColor = false
	b.BackgroundColor3 = CARD
	b.BackgroundTransparency = 0.1
	b.Font = BOLD_FONT
	b.TextColor3 = CREAM
	b.TextSize = 16
	b.Text = text
	corner(b, 6)
	local s = stroke(b, CREAM, 0.7)
	for key, value in props or {} do
		(b :: any)[key] = value
	end
	b.MouseEnter:Connect(function()
		s.Transparency = 0.2
	end)
	b.MouseLeave:Connect(function()
		s.Transparency = 0.7
	end)
	b.Activated:Connect(function()
		Sfx.play("PromptPress", 0.4)
		onClick()
	end)
	b.Parent = parent
	return b
end

local function panel(name: string, size: UDim2, position: UDim2, anchor: Vector2): Frame
	local f = Instance.new("Frame")
	f.Name = name
	f.BackgroundColor3 = BG
	f.BackgroundTransparency = 0.12
	f.Size = size
	f.Position = position
	f.AnchorPoint = anchor
	f.Visible = false
	corner(f, 10)
	stroke(f, CREAM, 0.8)
	f.Parent = gui
	return f
end

local function clear(frame: Instance)
	for _, child in frame:GetChildren() do
		if not child:IsA("UIListLayout") and not child:IsA("UIPadding") then
			child:Destroy()
		end
	end
end

local function send(action: string, ...: any)
	Remotes.get("Party"):FireServer(action, ...)
end

local function unlockedOrder(): number
	return player:GetAttribute("UnlockedMaps") or 1
end

local function isHost(): boolean
	return party ~= nil and party.hostUserId == player.UserId
end

---------------------------------------------------------------------------
-- Görünürlük
---------------------------------------------------------------------------

local function updateVisibility()
	local inGame = player:GetAttribute("InGame") == true
	local open = party == nil or party.state == "Open"
	local show = not inGame and open
	playButton.Visible = show and party == nil and not mapPanel.Visible
	partyPanel.Visible = show and party ~= nil
	if not show then
		mapPanel.Visible = false
		invitePopup.Visible = false
	end
end

local function openMapPanel()
	-- En son açılmış ve hazır olan haritayı seç
	if party then
		selectedMap = party.mapId
		selectedDifficulty = party.difficulty
	else
		for _, info in Maps.List do
			if info.ready and info.order <= unlockedOrder() then
				selectedMap = info.id
			end
		end
	end
	refreshMapPanel()
	mapPanel.Visible = true
	updateVisibility()
end

local function closeMapPanel()
	mapPanel.Visible = false
	updateVisibility()
end

---------------------------------------------------------------------------
-- Harita paneli
---------------------------------------------------------------------------

local mapCards: { [string]: { frame: TextButton, stroke: UIStroke } } = {}
local difficultyButtons: { [string]: { button: TextButton, stroke: UIStroke } } = {}

local function buildMapPanel()
	mapPanel = panel("MapPanel", UDim2.fromOffset(900, 470), UDim2.fromScale(0.5, 0.5), Vector2.new(0.5, 0.5))

	label(mapPanel, Text.get("Maps"), {
		Font = TITLE_FONT,
		TextSize = 30,
		Position = UDim2.fromOffset(26, 16),
		Size = UDim2.fromOffset(400, 36),
	})

	local row = Instance.new("Frame")
	row.BackgroundTransparency = 1
	row.Position = UDim2.fromOffset(26, 64)
	row.Size = UDim2.fromOffset(848, 250)
	row.Parent = mapPanel
	local layout = Instance.new("UIListLayout")
	layout.FillDirection = Enum.FillDirection.Horizontal
	layout.Padding = UDim.new(0, 16)
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.Parent = row

	for _, info in Maps.List do
		local card = Instance.new("TextButton")
		card.AutoButtonColor = false
		card.Text = ""
		card.BackgroundColor3 = CARD
		card.Size = UDim2.fromOffset(200, 250)
		card.LayoutOrder = info.order
		corner(card, 8)
		local cardStroke = stroke(card, GOLD, 1, 2)
		card.Parent = row

		label(card, string.format("%02d", info.order), {
			Name = "Number",
			Font = TITLE_FONT,
			TextSize = 42,
			TextColor3 = DIM,
			Position = UDim2.fromOffset(14, 10),
			Size = UDim2.fromOffset(100, 46),
		})
		label(card, Text.pick(info.name), {
			Name = "MapName",
			Font = BOLD_FONT,
			TextSize = 18,
			TextWrapped = true,
			TextYAlignment = Enum.TextYAlignment.Top,
			Position = UDim2.fromOffset(14, 64),
			Size = UDim2.fromOffset(172, 46),
		})
		label(card, Text.pick(info.description), {
			Name = "Description",
			TextSize = 13,
			TextColor3 = DIM,
			TextWrapped = true,
			TextYAlignment = Enum.TextYAlignment.Top,
			Position = UDim2.fromOffset(14, 114),
			Size = UDim2.fromOffset(172, 80),
		})
		label(card, "", {
			Name = "State",
			Font = BOLD_FONT,
			TextSize = 14,
			TextColor3 = RED,
			Position = UDim2.fromOffset(14, 200),
			Size = UDim2.fromOffset(172, 18),
		})
		label(card, "", {
			Name = "Hint",
			TextSize = 12,
			TextColor3 = DIM,
			Position = UDim2.fromOffset(14, 220),
			Size = UDim2.fromOffset(172, 16),
		})

		card.Activated:Connect(function()
			if info.ready and info.order <= unlockedOrder() then
				Sfx.play("PromptPress", 0.4)
				selectedMap = info.id
				refreshMapPanel()
			end
		end)
		mapCards[info.id] = { frame = card, stroke = cardStroke }
	end

	label(mapPanel, Text.get("Difficulty"), {
		Font = TITLE_FONT,
		TextSize = 20,
		Position = UDim2.fromOffset(26, 330),
		Size = UDim2.fromOffset(200, 40),
	})
	for i, difficulty in Maps.Difficulties do
		local hearts = string.rep("♥", difficulty.maxHealth)
		local b = button(mapPanel, `{Text.pick(difficulty.name)}  {hearts}`, {
			Position = UDim2.fromOffset(150 + (i - 1) * 170, 330),
			Size = UDim2.fromOffset(156, 40),
		}, function()
			selectedDifficulty = difficulty.id
			refreshMapPanel()
		end)
		local s = b:FindFirstChildOfClass("UIStroke") :: UIStroke
		difficultyButtons[difficulty.id] = { button = b, stroke = s }
	end

	mapConfirm = button(mapPanel, Text.get("CreateRoom"), {
		Position = UDim2.fromOffset(874 - 220, 404),
		Size = UDim2.fromOffset(220, 46),
		BackgroundColor3 = Color3.fromRGB(60, 52, 36),
		TextSize = 18,
	}, function()
		if party then
			send("setMap", selectedMap, selectedDifficulty)
		else
			send("create", selectedMap, selectedDifficulty)
		end
		closeMapPanel()
	end)

	button(mapPanel, Text.get("Close"), {
		Position = UDim2.fromOffset(26, 404),
		Size = UDim2.fromOffset(140, 46),
	}, closeMapPanel)
end

refreshMapPanel = function()
	local unlocked = unlockedOrder()
	for _, info in Maps.List do
		local card = mapCards[info.id]
		local state = card.frame:FindFirstChild("State") :: TextLabel
		local hint = card.frame:FindFirstChild("Hint") :: TextLabel
		local available = info.ready and info.order <= unlocked
		if not info.ready then
			state.Text = Text.get("ComingSoon")
			state.TextColor3 = DIM
			hint.Text = ""
		elseif info.order > unlocked then
			state.Text = "🔒 " .. Text.get("Locked")
			state.TextColor3 = RED
			hint.Text = Text.get("LockedHint")
		else
			state.Text = ""
			hint.Text = ""
		end
		card.frame.BackgroundTransparency = if available then 0 else 0.5
		card.stroke.Transparency = if info.id == selectedMap then 0 else 1
	end
	for id, entry in difficultyButtons do
		local selected = id == selectedDifficulty
		entry.stroke.Color = if selected then GOLD else CREAM
		entry.button.TextColor3 = if selected then GOLD else CREAM
		entry.button.BackgroundColor3 = if selected then Color3.fromRGB(45, 40, 30) else CARD
	end
	mapConfirm.Text = if party then Text.get("Select") else Text.get("CreateRoom")
end

---------------------------------------------------------------------------
-- Oda paneli
---------------------------------------------------------------------------

local function memberRow(member: PartyMember, order: number)
	local row = Instance.new("Frame")
	row.BackgroundColor3 = CARD
	row.Size = UDim2.new(1, 0, 0, 38)
	row.LayoutOrder = order
	corner(row, 6)
	row.Parent = partyContent

	label(row, member.name, {
		Font = BOLD_FONT,
		Position = UDim2.fromOffset(10, 0),
		Size = UDim2.new(1, -150, 1, 0),
		TextTruncate = Enum.TextTruncate.AtEnd,
	})
	if member.host then
		label(row, Text.get("Host"), {
			TextSize = 12,
			TextColor3 = GOLD,
			TextXAlignment = Enum.TextXAlignment.Right,
			Position = UDim2.new(1, -140, 0, 0),
			Size = UDim2.fromOffset(130, 38),
		})
	else
		label(row, if member.ready then "✓ " .. Text.get("Ready") else Text.get("NotReady"), {
			TextSize = 12,
			TextColor3 = if member.ready then GREEN else DIM,
			TextXAlignment = Enum.TextXAlignment.Right,
			Position = UDim2.new(1, if isHost() then -190 else -140, 0, 0),
			Size = UDim2.fromOffset(130, 38),
		})
		if isHost() then
			button(row, Text.get("Kick"), {
				TextSize = 12,
				TextColor3 = RED,
				Position = UDim2.new(1, -52, 0, 5),
				Size = UDim2.fromOffset(44, 28),
			}, function()
				local target = Players:GetPlayerByUserId(member.userId)
				if target then
					send("kick", target)
				end
			end)
		end
	end
end

local function sectionTitle(text: string, order: number)
	label(partyContent, text, {
		Font = TITLE_FONT,
		TextSize = 16,
		TextColor3 = DIM,
		Size = UDim2.new(1, 0, 0, 26),
		LayoutOrder = order,
	})
end

local function lobbyPlayers(): { Player }
	local list = {}
	for _, other in Players:GetPlayers() do
		if other ~= player and other:GetAttribute("PartyId") == nil and other:GetAttribute("InGame") ~= true then
			table.insert(list, other)
		end
	end
	table.sort(list, function(a, b)
		return a.DisplayName < b.DisplayName
	end)
	return list
end

local function refreshPartyPanel()
	if not party then
		updateVisibility()
		return
	end
	clear(partyContent)
	local order = 0
	local function nextOrder(): number
		order += 1
		return order
	end

	local info = Maps.get(party.mapId)
	local difficulty = Maps.difficulty(party.difficulty)
	label(partyContent, Text.get("Room"), {
		Font = TITLE_FONT,
		TextSize = 26,
		Size = UDim2.new(1, 0, 0, 32),
		LayoutOrder = nextOrder(),
	})
	label(partyContent, `{if info then Text.pick(info.name) else "?"} · {if difficulty then Text.pick(difficulty.name) else "?"}`, {
		TextSize = 14,
		TextColor3 = GOLD,
		Size = UDim2.new(1, 0, 0, 20),
		LayoutOrder = nextOrder(),
	})

	sectionTitle(`{#party.members}/{Config.MaxPlayers}`, nextOrder())
	local myReady = false
	local allReady = true
	for _, member in party.members do
		memberRow(member, nextOrder())
		if member.userId == player.UserId then
			myReady = member.ready
		end
		if not member.ready then
			allReady = false
		end
	end

	-- Davet listesi (sadece kurucu)
	if isHost() and #party.members < Config.MaxPlayers then
		sectionTitle(Text.get("LobbyPlayers"), nextOrder())
		local others = lobbyPlayers()
		if #others == 0 then
			label(partyContent, Text.get("NoLobbyPlayers"), {
				TextSize = 13,
				TextColor3 = DIM,
				Size = UDim2.new(1, 0, 0, 24),
				LayoutOrder = nextOrder(),
			})
		end
		for _, other in others do
			local row = Instance.new("Frame")
			row.BackgroundTransparency = 1
			row.Size = UDim2.new(1, 0, 0, 34)
			row.LayoutOrder = nextOrder()
			row.Parent = partyContent
			label(row, other.DisplayName, {
				Position = UDim2.fromOffset(10, 0),
				Size = UDim2.new(1, -140, 1, 0),
				TextTruncate = Enum.TextTruncate.AtEnd,
			})
			local invited = table.find(party.invited, other.UserId) ~= nil
			local b = button(row, if invited then Text.get("Invited") else Text.get("Invite"), {
				TextSize = 12,
				Position = UDim2.new(1, -124, 0, 3),
				Size = UDim2.fromOffset(120, 28),
				TextColor3 = if invited then DIM else GOLD,
			}, function()
				if not invited then
					send("invite", other)
				end
			end)
			b.Active = not invited
		end
	end

	-- Durum yazısı
	local status = ""
	if isHost() and not allReady then
		status = Text.get("WaitingReady")
	elseif not isHost() and myReady then
		status = Text.get("WaitingHost")
	end
	if status ~= "" then
		label(partyContent, status, {
			TextSize = 13,
			TextColor3 = DIM,
			TextWrapped = true,
			Size = UDim2.new(1, 0, 0, 34),
			LayoutOrder = nextOrder(),
		})
	end

	-- Alt düğmeler
	local buttons = Instance.new("Frame")
	buttons.BackgroundTransparency = 1
	buttons.Size = UDim2.new(1, 0, 0, 0)
	buttons.AutomaticSize = Enum.AutomaticSize.Y
	buttons.LayoutOrder = nextOrder()
	buttons.Parent = partyContent
	local layout = Instance.new("UIListLayout")
	layout.Padding = UDim.new(0, 8)
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.Parent = buttons

	if isHost() then
		button(buttons, Text.get("Start"), {
			Size = UDim2.new(1, 0, 0, 46),
			TextSize = 20,
			LayoutOrder = 1,
			BackgroundColor3 = if allReady then Color3.fromRGB(70, 58, 34) else CARD,
			TextColor3 = if allReady then GOLD else DIM,
		}, function()
			send("start")
		end)
		button(buttons, Text.get("ChangeMap"), {
			Size = UDim2.new(1, 0, 0, 36),
			LayoutOrder = 2,
		}, openMapPanel)
	else
		button(buttons, if myReady then "✓ " .. Text.get("Ready") else Text.get("Ready"), {
			Size = UDim2.new(1, 0, 0, 46),
			TextSize = 20,
			LayoutOrder = 1,
			BackgroundColor3 = if myReady then Color3.fromRGB(40, 60, 36) else CARD,
			TextColor3 = if myReady then GREEN else CREAM,
		}, function()
			send("ready", not myReady)
		end)
	end
	button(buttons, Text.get("Leave"), {
		Size = UDim2.new(1, 0, 0, 36),
		LayoutOrder = 3,
		TextColor3 = RED,
	}, function()
		send("leave")
	end)

	updateVisibility()
end

local function buildPartyPanel()
	partyPanel = panel("PartyPanel", UDim2.fromOffset(340, 0), UDim2.new(1, -20, 0.5, 0), Vector2.new(1, 0.5))
	partyPanel.AutomaticSize = Enum.AutomaticSize.Y

	partyContent = Instance.new("Frame")
	partyContent.BackgroundTransparency = 1
	partyContent.Size = UDim2.new(1, 0, 0, 0)
	partyContent.AutomaticSize = Enum.AutomaticSize.Y
	partyContent.Parent = partyPanel
	local padding = Instance.new("UIPadding")
	padding.PaddingTop = UDim.new(0, 16)
	padding.PaddingBottom = UDim.new(0, 16)
	padding.PaddingLeft = UDim.new(0, 16)
	padding.PaddingRight = UDim.new(0, 16)
	padding.Parent = partyContent
	local layout = Instance.new("UIListLayout")
	layout.Padding = UDim.new(0, 6)
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.Parent = partyContent
end

---------------------------------------------------------------------------
-- Davet kutusu
---------------------------------------------------------------------------

local function buildInvitePopup()
	invitePopup = panel("InvitePopup", UDim2.fromOffset(420, 120), UDim2.new(0.5, 0, 0, 24), Vector2.new(0.5, 0))
	invitePopup.ZIndex = 5

	inviteText = label(invitePopup, "", {
		TextXAlignment = Enum.TextXAlignment.Center,
		TextWrapped = true,
		Position = UDim2.fromOffset(16, 12),
		Size = UDim2.new(1, -32, 0, 44),
	})
	button(invitePopup, Text.get("Accept"), {
		Position = UDim2.fromOffset(16, 66),
		Size = UDim2.new(0.5, -24, 0, 40),
		TextColor3 = GREEN,
	}, function()
		if pendingInvite then
			send("accept", pendingInvite)
		end
		pendingInvite = nil
		invitePopup.Visible = false
	end)
	button(invitePopup, Text.get("Decline"), {
		Position = UDim2.new(0.5, 8, 0, 66),
		Size = UDim2.new(0.5, -24, 0, 40),
		TextColor3 = RED,
	}, function()
		if pendingInvite then
			send("decline", pendingInvite)
		end
		pendingInvite = nil
		invitePopup.Visible = false
	end)
end

local function showInvite(partyId: string, hostName: string)
	if player:GetAttribute("InGame") or party then
		send("decline", partyId)
		return
	end
	pendingInvite = partyId
	inviteText.Text = string.format(Text.get("InviteFrom"), hostName)
	invitePopup.Visible = true
	invitePopup.Position = UDim2.new(0.5, 0, 0, -140)
	TweenService:Create(invitePopup, TweenInfo.new(0.3, Enum.EasingStyle.Back), { Position = UDim2.new(0.5, 0, 0, 24) }):Play()
	-- 20 saniye içinde cevap verilmezse kutu kapanır
	task.delay(20, function()
		if pendingInvite == partyId then
			send("decline", partyId)
			pendingInvite = nil
			invitePopup.Visible = false
		end
	end)
end

---------------------------------------------------------------------------
-- Başlatma
---------------------------------------------------------------------------

local function watchPlayer(other: Player)
	other:GetAttributeChangedSignal("PartyId"):Connect(refreshPartyPanel)
	other:GetAttributeChangedSignal("InGame"):Connect(refreshPartyPanel)
end

local function fitScreen(scale: UIScale)
	local camera = Workspace.CurrentCamera
	if not camera then
		return
	end
	local size = camera.ViewportSize
	scale.Scale = math.clamp(math.min(size.X / 1280, size.Y / 720), 0.5, 1.25)
end

function Menu.init()
	gui = Instance.new("ScreenGui")
	gui.Name = "Ward13Menu"
	gui.ResetOnSpawn = false
	gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	gui.DisplayOrder = 5
	gui.Parent = player:WaitForChild("PlayerGui")

	playButton = button(gui, Text.get("Play"), {
		Name = "PlayButton",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -40),
		Size = UDim2.fromOffset(240, 64),
		Font = TITLE_FONT,
		TextSize = 34,
		BackgroundColor3 = BG,
		BackgroundTransparency = 0.15,
	}, openMapPanel)

	buildMapPanel()
	buildPartyPanel()
	buildInvitePopup()

	-- Telefon ekranlarında her şey orantılı küçülür (her parça kendi bağlantı noktası etrafında)
	local scales = {}
	for _, item in { playButton, mapPanel, partyPanel, invitePopup } :: { GuiObject } do
		local scale = Instance.new("UIScale")
		scale.Parent = item
		table.insert(scales, scale)
	end
	local function fitAll()
		for _, scale in scales do
			fitScreen(scale)
		end
	end
	fitAll()
	local camera = Workspace.CurrentCamera
	if camera then
		camera:GetPropertyChangedSignal("ViewportSize"):Connect(fitAll)
	end

	Remotes.get("PartyState").OnClientEvent:Connect(function(state: PartyState?)
		party = state
		if party then
			invitePopup.Visible = false
			pendingInvite = nil
		end
		if mapPanel.Visible then
			refreshMapPanel()
		end
		refreshPartyPanel()
		updateVisibility()
	end)
	Remotes.get("PartyInvite").OnClientEvent:Connect(showInvite)

	player:GetAttributeChangedSignal("InGame"):Connect(updateVisibility)
	player:GetAttributeChangedSignal("UnlockedMaps"):Connect(function()
		if mapPanel.Visible then
			refreshMapPanel()
		end
	end)
	for _, other in Players:GetPlayers() do
		watchPlayer(other)
	end
	Players.PlayerAdded:Connect(function(other)
		watchPlayer(other)
		refreshPartyPanel()
	end)
	Players.PlayerRemoving:Connect(function()
		task.defer(refreshPartyPanel)
	end)

	updateVisibility()
end

return Menu
