-- Oda sistemi: kurucu harita ve zorluk seçip oda kurar, lobideki oyuncuları davet eder.
-- Herkes hazır olunca kurucu başlatır. Oyuncunun odası PartyId özelliğinde, oyunda olup olmadığı InGame'de durur.
-- İstemciden gelen her şey doğrulanır: kim ne yapabilir, harita açık mı, oda dolu mu.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Maps = require(Shared:WaitForChild("Maps"))
local Remotes = require(Shared:WaitForChild("Remotes"))

local ProgressService = require(script.Parent:WaitForChild("ProgressService"))

export type Party = {
	id: string,
	host: Player,
	members: { Player },
	ready: { [Player]: boolean },
	invited: { [Player]: boolean },
	mapId: string,
	difficulty: string,
	state: string, -- "Open" | "Starting" | "InGame"
}

local PartyService = {}

-- Kurucu başlatınca çağrılır (GameService bağlar).
PartyService.onStart = nil :: ((Party) -> ())?

local parties: { [string]: Party } = {}
local nextId = 0

local function partyOf(player: Player): Party?
	local id = player:GetAttribute("PartyId")
	return if typeof(id) == "string" then parties[id] else nil
end

local function isFree(player: Player): boolean
	return player.Parent == Players and not player:GetAttribute("InGame") and partyOf(player) == nil
end

local function notify(player: Player, key: string, value: string?)
	Remotes.get("Notify"):FireClient(player, key, value)
end

local function snapshot(party: Party)
	local members = {}
	for _, member in party.members do
		table.insert(members, {
			userId = member.UserId,
			name = member.DisplayName,
			ready = member == party.host or party.ready[member] == true,
			host = member == party.host,
		})
	end
	local invited = {}
	for player in party.invited do
		table.insert(invited, player.UserId)
	end
	return {
		id = party.id,
		hostUserId = party.host.UserId,
		mapId = party.mapId,
		difficulty = party.difficulty,
		state = party.state,
		members = members,
		invited = invited,
	}
end

function PartyService.broadcast(party: Party)
	local state = snapshot(party)
	for _, member in party.members do
		Remotes.get("PartyState"):FireClient(member, state)
	end
end

local function removeMember(party: Party, player: Player)
	local index = table.find(party.members, player)
	if not index then
		return
	end
	table.remove(party.members, index)
	party.ready[player] = nil
	if player.Parent then
		player:SetAttribute("PartyId", nil)
		Remotes.get("PartyState"):FireClient(player, nil)
	end
	if #party.members == 0 then
		parties[party.id] = nil
		return
	end
	if party.host == player then
		party.host = party.members[1]
	end
	PartyService.broadcast(party)
end

local function validChoice(player: Player, mapId: any, difficulty: any): boolean
	if typeof(mapId) ~= "string" or typeof(difficulty) ~= "string" then
		return false
	end
	local info = Maps.get(mapId)
	return info ~= nil and info.ready and Maps.difficulty(difficulty) ~= nil and ProgressService.isUnlocked(player, info.order)
end

local actions: { [string]: (Player, ...any) -> () } = {}

function actions.create(player: Player, mapId: any, difficulty: any)
	if not isFree(player) or not validChoice(player, mapId, difficulty) then
		return
	end
	nextId += 1
	local party: Party = {
		id = tostring(nextId),
		host = player,
		members = { player },
		ready = {},
		invited = {},
		mapId = mapId,
		difficulty = difficulty,
		state = "Open",
	}
	parties[party.id] = party
	player:SetAttribute("PartyId", party.id)
	PartyService.broadcast(party)
end

function actions.setMap(player: Player, mapId: any, difficulty: any)
	local party = partyOf(player)
	if not party or party.host ~= player or party.state ~= "Open" or not validChoice(player, mapId, difficulty) then
		return
	end
	party.mapId = mapId
	party.difficulty = difficulty
	party.ready = {} -- seçim değişti, herkes yeniden onaylasın
	PartyService.broadcast(party)
end

function actions.invite(player: Player, target: any)
	local party = partyOf(player)
	if not party or party.host ~= player or party.state ~= "Open" then
		return
	end
	if typeof(target) ~= "Instance" or not target:IsA("Player") or target == player or not isFree(target) then
		return
	end
	if #party.members >= Config.MaxPlayers then
		return
	end
	party.invited[target] = true
	Remotes.get("PartyInvite"):FireClient(target, party.id, player.DisplayName)
	PartyService.broadcast(party)
end

function actions.accept(player: Player, partyId: any)
	local party = if typeof(partyId) == "string" then parties[partyId] else nil
	if not party or not party.invited[player] then
		return
	end
	party.invited[player] = nil
	if party.state ~= "Open" or not isFree(player) or #party.members >= Config.MaxPlayers then
		PartyService.broadcast(party)
		return
	end
	table.insert(party.members, player)
	player:SetAttribute("PartyId", party.id)
	PartyService.broadcast(party)
end

function actions.decline(player: Player, partyId: any)
	local party = if typeof(partyId) == "string" then parties[partyId] else nil
	if party and party.invited[player] then
		party.invited[player] = nil
		PartyService.broadcast(party)
	end
end

function actions.leave(player: Player)
	local party = partyOf(player)
	if party and party.state == "Open" then
		removeMember(party, player)
	end
end

function actions.kick(player: Player, target: any)
	local party = partyOf(player)
	if not party or party.host ~= player or party.state ~= "Open" then
		return
	end
	if typeof(target) == "Instance" and target:IsA("Player") and target ~= player and table.find(party.members, target) then
		removeMember(party, target)
	end
end

function actions.ready(player: Player, value: any)
	local party = partyOf(player)
	if party and party.state == "Open" and typeof(value) == "boolean" then
		party.ready[player] = value
		PartyService.broadcast(party)
	end
end

function actions.start(player: Player)
	local party = partyOf(player)
	if not party or party.host ~= player or party.state ~= "Open" then
		return
	end
	local info = Maps.get(party.mapId)
	if not info then
		return
	end
	for _, member in party.members do
		if member ~= party.host and not party.ready[member] then
			notify(player, "WaitingReady")
			return
		end
		if not ProgressService.isUnlocked(member, info.order) then
			notify(player, "NotUnlocked", member.DisplayName)
			return
		end
	end
	party.state = "Starting"
	party.invited = {}
	PartyService.broadcast(party)
	local callback = PartyService.onStart
	if callback then
		task.spawn(callback, party)
	end
end

-- Oyun bitince oda lobide açık hale döner; herkes yeniden hazır olmalı.
function PartyService.reopen(party: Party)
	if parties[party.id] ~= party then
		return
	end
	party.state = "Open"
	party.ready = {}
	PartyService.broadcast(party)
end

function PartyService.init()
	Remotes.get("Party").OnServerEvent:Connect(function(player, action, ...)
		local handler = if typeof(action) == "string" then actions[action] else nil
		if handler then
			handler(player, ...)
		end
	end)

	Players.PlayerRemoving:Connect(function(player)
		local party = partyOf(player)
		if party then
			removeMember(party, player)
		end
		for _, other in parties do
			if other.invited[player] then
				other.invited[player] = nil
				PartyService.broadcast(other)
			end
		end
	end)
end

return PartyService
