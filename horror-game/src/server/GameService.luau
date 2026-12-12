-- Oyun akışı: kurucu başlatınca asansör animasyonu, harita kurulumu, oyun ve bitiş.
-- Aynı sunucuda birden fazla oda oynayabilir; her oyun kendi haritasını lobiden uzakta, ayrı bir yerde (slot) kurar.
-- Ölen oyuncu birkaç saniye sonra öldüğü kanadın girişinde doğar. Oyun, biri final odasındaki çıkıştan
-- kaçınca kazanılır; herkes oyundan çıkarsa biter.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Maps = require(Shared:WaitForChild("Maps"))
local Remotes = require(Shared:WaitForChild("Remotes"))

local Server = script.Parent
local PartyService = require(Server:WaitForChild("PartyService"))
local PlayerService = require(Server:WaitForChild("PlayerService"))
local ProgressService = require(Server:WaitForChild("ProgressService"))
local OpenMap = require(Server:WaitForChild("OpenMap"))

local SLOT_SPACING = 6000 -- oyunların haritaları arasındaki mesafe
local ELEVATOR_CLOSE_TIME = 1.6 -- asansör kapıları kapanıp ekran sallanırken bekleme

type Match = {
	party: PartyService.Party,
	slot: number,
	order: number,
	map: OpenMap.OpenMap,
	players: { Player }, -- oyuna başlayan herkes
	alive: { [Player]: boolean },
	ended: boolean,
}

local GameService = {}

local matches: { Match } = {}
local usedSlots: { [number]: boolean } = {}

local function freeSlot(): number
	local slot = 1
	while usedSlots[slot] do
		slot += 1
	end
	usedSlots[slot] = true
	return slot
end

local function aliveCount(match: Match): number
	local count = 0
	for _ in match.alive do
		count += 1
	end
	return count
end

local function finish(match: Match, won: boolean)
	if match.ended then
		return
	end
	match.ended = true
	for _, player in match.players do
		if player.Parent then
			Remotes.get("Notify"):FireClient(player, if won then "ReachedEnd" else "AllDead")
		end
	end
	if won then
		for _, player in match.players do
			if player.Parent then
				ProgressService.completeMap(player, match.order)
			end
		end
	end

	task.wait(if won then 10 else 3)
	match.map:destroy()
	for player in match.alive do
		player:SetAttribute("InGame", false)
		if player.Parent then
			player:LoadCharacter()
			if won then
				Remotes.get("Notify"):FireClient(player, "MapCompleted")
			end
		end
	end
	match.alive = {}
	usedSlots[match.slot] = nil
	local index = table.find(matches, match)
	if index then
		table.remove(matches, index)
	end
	PartyService.reopen(match.party)
end

local function matchOf(player: Player): Match?
	for _, match in matches do
		if match.alive[player] then
			return match
		end
	end
	return nil
end

local function playerLeft(player: Player)
	local match = matchOf(player)
	if match then
		match.alive[player] = nil
		match.map:removePlayer(player)
		if player.Parent then
			player:SetAttribute("InGame", false)
		end
		if aliveCount(match) == 0 then
			task.spawn(finish, match, false)
		end
	end
end

-- Ölen oyuncunun yeniden doğacağı yer: oyundaysa öldüğü kanadın girişi.
local function respawnPoint(player: Player, deathPosition: Vector3?): CFrame?
	local match = matchOf(player)
	if not match or match.ended then
		return nil
	end
	return match.map:respawnCFrame(deathPosition)
end

local function start(party: PartyService.Party)
	local info = Maps.get(party.mapId)
	local difficulty = Maps.difficulty(party.difficulty)
	if not info or not difficulty then
		PartyService.reopen(party)
		return
	end

	local players = table.clone(party.members)
	for _, player in players do
		Remotes.get("Elevator"):FireClient(player)
	end
	task.wait(ELEVATOR_CLOSE_TIME)

	local slot = freeSlot()
	local seed = Random.new():NextInteger(1, 2 ^ 30)
	local map = OpenMap.new(CFrame.new(slot * SLOT_SPACING, 0, 0), `Game{slot}`, seed, table.clone(players), difficulty.id)
	local match: Match = {
		party = party,
		slot = slot,
		order = info.order,
		map = map,
		players = players,
		alive = {},
		ended = false,
	}
	table.insert(matches, match)
	map.onWin = function()
		finish(match, true)
	end

	local spawn = map:start()
	for i, player in players do
		local character = player.Character
		if player.Parent and character then
			match.alive[player] = true
			player:SetAttribute("InGame", true)
			PlayerService.resetForGame(player, difficulty.maxHealth)
			character:PivotTo(spawn * CFrame.new((i - 2.5) * 2.5, 0, 0))
		else
			map:removePlayer(player)
		end
	end
	map:updateAttributes()

	party.state = "InGame"
	PartyService.broadcast(party)
	if aliveCount(match) == 0 then
		task.spawn(finish, match, false)
	end
end

function GameService.init()
	PartyService.onStart = start
	PlayerService.respawnPoint = respawnPoint
	Players.PlayerRemoving:Connect(playerLeft)
	-- Dolaptan çıkmak (istemci E'ye basınca)
	Remotes.get("Hide").OnServerEvent:Connect(function(player)
		local match = matchOf(player)
		if match then
			match.map:exitHide(player)
		end
	end)
end

return GameService
