-- Oyuncu ayarları: 3 can, karakter yükleme ve yeniden doğma, fener ve pil.
-- Pil sunucuda tutulur (Battery özelliği). El feneri sağ eldedir; ışığı ve camı herkese görünür.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Remotes = require(Shared:WaitForChild("Remotes"))
local FlashlightModel = require(Shared:WaitForChild("FlashlightModel"))

local PlayerService = {}

-- Oyuncu ölünce çağrılır.
PlayerService.onDied = nil :: ((Player) -> ())?
-- Yeniden doğarken nerede doğacağını söyler (GameService bağlar). nil dönerse lobide doğar.
PlayerService.respawnPoint = nil :: ((Player, Vector3?) -> CFrame?)?

local function syncLight(player: Player)
	local character = player.Character
	local model = character and character:FindFirstChild("HandFlashlight") :: Model?
	if not model then
		return
	end
	local on = player:GetAttribute("FlashlightOn") == true
	local point = model:FindFirstChild("LightPoint")
	local light = point and point:FindFirstChild("Flashlight") :: SpotLight?
	if light then
		light.Enabled = on
	end
	FlashlightModel.setLens(model, on)
end

-- El fenerini karakterin sağ eline takar (R15: RightHand, R6: Right Arm).
local function attachFlashlight(character: Model)
	local hand = (character:WaitForChild("RightHand", 3) or character:FindFirstChild("Right Arm")) :: BasePart?
	if not hand then
		return
	end
	local offset
	if hand.Name == "RightHand" then
		-- Yumruğun içinden öne doğru çıksın
		offset = CFrame.new(0, -0.12, -0.3)
	else
		offset = CFrame.new(0, -0.95, -0.45)
	end
	local model = FlashlightModel.new()
	model:PivotTo(hand.CFrame * offset)
	local grip = model.PrimaryPart :: BasePart
	local weld = Instance.new("Weld")
	weld.Name = "FlashlightWeld"
	weld.Part0 = hand
	weld.Part1 = grip
	weld.C0 = offset
	weld.Parent = grip
	FlashlightModel.makeLight(model:FindFirstChild("LightPoint") :: BasePart)
	model.Parent = character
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

	player:SetAttribute("FlashlightOn", false)
	task.spawn(function()
		attachFlashlight(character)
		syncLight(player)
	end)

	humanoid.Died:Once(function()
		player:SetAttribute("FlashlightOn", false)
		syncLight(player)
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
	-- Fener başka yerden de kapatılabilir (ör. dolaba saklanınca): ışık özelliği izler
	player:GetAttributeChangedSignal("FlashlightOn"):Connect(function()
		syncLight(player)
	end)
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
		if not humanoid or humanoid.Health <= 0 or player:GetAttribute("Hiding") then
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
