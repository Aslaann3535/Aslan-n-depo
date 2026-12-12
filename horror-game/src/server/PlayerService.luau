-- Oyuncu ayarları: 3 can, karakter yükleme ve yeniden doğma, fener ve pil.
-- Pil sunucuda tutulur (Battery özelliği), fener ışığı başı ışığı olarak herkese görünür.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Remotes = require(Shared:WaitForChild("Remotes"))

local PlayerService = {}

-- Oyuncu ölünce çağrılır.
PlayerService.onDied = nil :: ((Player) -> ())?
-- Yeniden doğarken nerede doğacağını söyler (GameService bağlar). nil dönerse lobide doğar.
PlayerService.respawnPoint = nil :: ((Player, Vector3?) -> CFrame?)?

local function headLight(player: Player): SpotLight?
	local character = player.Character
	local head = character and character:FindFirstChild("Head")
	return head and head:FindFirstChild("Flashlight") :: SpotLight?
end

local function syncLight(player: Player)
	local light = headLight(player)
	if light then
		light.Enabled = player:GetAttribute("FlashlightOn") == true
	end
end

local function setupCharacter(player: Player, character: Model)
	local humanoid = character:WaitForChild("Humanoid") :: Humanoid
	-- Oyundayken zorluğun canı geçerli (Kabus'ta 1), lobide normal can
	local maxHealth = Config.MaxHealth
	if player:GetAttribute("InGame") then
		maxHealth = player:GetAttribute("MaxHealth") or Config.MaxHealth
	end
	humanoid.MaxHealth = maxHealth
	humanoid.Health = maxHealth
	humanoid.WalkSpeed = Config.WalkSpeed
	player:SetAttribute("MaxHealth", maxHealth)

	local head = character:WaitForChild("Head")
	local light = Instance.new("SpotLight")
	light.Name = "Flashlight"
	light.Face = Enum.NormalId.Front
	light.Range = 45
	light.Angle = 50
	light.Brightness = 2.5
	light.Shadows = true
	light.Color = Color3.fromRGB(255, 244, 214)
	light.Enabled = false
	light.Parent = head
	player:SetAttribute("FlashlightOn", false)

	humanoid.Died:Once(function()
		player:SetAttribute("FlashlightOn", false)
		local root = character:FindFirstChild("HumanoidRootPart") :: BasePart?
		local deathPosition = if root then root.Position else nil
		local callback = PlayerService.onDied
		if callback then
			task.spawn(callback, player)
		end
		task.delay(Config.RespawnTime, function()
			if not player.Parent or player.Character ~= character then
				return
			end
			local getPoint = PlayerService.respawnPoint
			local point = if getPoint then getPoint(player, deathPosition) else nil
			player:LoadCharacter()
			local newCharacter = player.Character
			if point and newCharacter then
				newCharacter:PivotTo(point)
				Remotes.get("Notify"):FireClient(player, "Respawned")
			end
		end)
	end)
end

local function onPlayerAdded(player: Player)
	player:SetAttribute("Battery", Config.BatteryMax)
	player:SetAttribute("FlashlightOn", false)
	player:SetAttribute("InGame", false)
	player.CharacterAdded:Connect(function(character)
		setupCharacter(player, character)
	end)
	player:LoadCharacter()
end

-- Yeni oyuna başlarken: pili doldur, feneri kapat, canı zorluğa göre ayarla (Kabus'ta 1).
function PlayerService.resetForGame(player: Player, maxHealth: number)
	player:SetAttribute("Battery", Config.BatteryMax)
	player:SetAttribute("FlashlightOn", false)
	player:SetAttribute("MaxHealth", maxHealth)
	syncLight(player)
	local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
	if humanoid then
		humanoid.MaxHealth = maxHealth
		humanoid.Health = maxHealth
	end
end

function PlayerService.init()
	Players.PlayerAdded:Connect(onPlayerAdded)
	for _, player in Players:GetPlayers() do
		task.spawn(onPlayerAdded, player)
	end

	Remotes.get("ToggleFlashlight").OnServerEvent:Connect(function(player)
		local humanoid = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
		if not humanoid or humanoid.Health <= 0 then
			return
		end
		local on = not player:GetAttribute("FlashlightOn")
		if on and (player:GetAttribute("Battery") or 0) <= 0 then
			on = false
		end
		player:SetAttribute("FlashlightOn", on)
		syncLight(player)
	end)

	-- Açık fenerlerin pilini azalt.
	task.spawn(function()
		while true do
			local dt = task.wait(0.25)
			for _, player in Players:GetPlayers() do
				if player:GetAttribute("FlashlightOn") then
					local battery = math.max(0, (player:GetAttribute("Battery") or 0) - Config.BatteryDrain * dt)
					player:SetAttribute("Battery", battery)
					if battery <= 0 then
						player:SetAttribute("FlashlightOn", false)
						syncLight(player)
					end
				end
			end
		end
	end)
end

return PlayerService
