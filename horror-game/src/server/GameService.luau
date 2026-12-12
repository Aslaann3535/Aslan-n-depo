-- Oyun akışı: lobide asansöre binenler için geri sayım, 13. kata iniş, oyun ve bitiş.
-- Durumlar: Lobby -> Starting -> Playing -> Ending -> Lobby
-- Not: Şimdilik tek sunucuda tek oyun var. Oyun sürerken gelenler lobide bekler.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Remotes = require(Shared:WaitForChild("Remotes"))

local Server = script.Parent
local Lobby = require(Server:WaitForChild("Lobby"))
local PlayerService = require(Server:WaitForChild("PlayerService"))
local RoomGenerator = require(Server:WaitForChild("RoomGenerator"))

local GameService = {}

local state = "Lobby"
local party: { [Player]: boolean } = {}
local countdownEnds: number? = nil

local function partySize(): number
	local count = 0
	for _ in party do
		count += 1
	end
	return count
end

local function notifyParty(key: string)
	for player in party do
		Remotes.get("Notify"):FireClient(player, key)
	end
end

local function endGame(won: boolean)
	if state ~= "Playing" then
		return
	end
	state = "Ending"
	notifyParty(if won then "ReachedEnd" else "AllDead")
	task.wait(if won then 12 else 3)
	for player in party do
		player:SetAttribute("InGame", false)
		if player.Parent then
			player:LoadCharacter()
		end
	end
	party = {}
	RoomGenerator.clear()
	state = "Lobby"
end

local function leaveParty(player: Player)
	if not party[player] then
		return
	end
	party[player] = nil
	player:SetAttribute("InGame", false)
	if state == "Playing" and partySize() == 0 then
		task.spawn(endGame, false)
	end
end

local function startGame(players: { Player })
	state = "Starting"
	countdownEnds = nil
	party = {}
	for i, player in players do
		if i > Config.MaxPlayers then
			break
		end
		party[player] = true
		player:SetAttribute("InGame", true)
		PlayerService.resetForGame(player)
	end

	Lobby.setDoors(false)
	Lobby.setBoard("▼ 13")
	for player in party do
		Remotes.get("Elevator"):FireClient(player)
	end
	task.wait(1.3) -- ekran kararana kadar bekle

	local spawn = RoomGenerator.start()
	local i = 0
	for player in party do
		local character = player.Character
		if character then
			character:PivotTo(spawn * CFrame.new((i - 1.5) * 2.5, 0, 0))
		end
		i += 1
	end

	task.wait(1.5)
	Lobby.setDoors(true)
	state = "Playing"
	if partySize() == 0 then
		task.spawn(endGame, false)
	end
end

local function lobbyTick()
	local inside = Lobby.playersInElevator()
	if #inside == 0 then
		countdownEnds = nil
		Lobby.setBoard(if state == "Lobby" then "ASANSÖRE BİN\nENTER THE ELEVATOR" else "OYUN SÜRÜYOR\nGAME IN PROGRESS")
		return
	end
	if state ~= "Lobby" then
		Lobby.setBoard("OYUN SÜRÜYOR\nGAME IN PROGRESS")
		return
	end

	local now = os.clock()
	local deadline = countdownEnds or (now + Config.LobbyCountdown)
	local waiting = 0
	for _, player in Players:GetPlayers() do
		if not player:GetAttribute("InGame") then
			waiting += 1
		end
	end
	if #inside >= math.min(waiting, Config.MaxPlayers) then
		deadline = math.min(deadline, now + Config.LobbyCountdownFull)
	end
	countdownEnds = deadline

	local remaining = math.max(0, math.ceil(deadline - now))
	Lobby.setBoard(`{math.min(#inside, Config.MaxPlayers)}/{Config.MaxPlayers}   {remaining}`)
	if remaining <= 0 then
		task.spawn(startGame, inside)
	end
end

function GameService.init()
	PlayerService.onDied = leaveParty
	Players.PlayerRemoving:Connect(leaveParty)

	RoomGenerator.onDoorOpened = function(number: number, _player: Player)
		if number >= Config.RoomCount and state == "Playing" then
			endGame(true)
		end
	end

	Lobby.setDoors(true)
	task.spawn(function()
		while true do
			if state == "Lobby" or state == "Playing" then
				lobbyTick()
			end
			task.wait(0.5)
		end
	end)
end

return GameService
