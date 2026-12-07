local player = GetListenServerHost();
if (player == null) return;
local left = player.GetBoneOrigin(player.LookupBone("ValveBiped.Bip01_L_Hand"));
local right = player.GetBoneOrigin(player.LookupBone("ValveBiped.Bip01_R_Hand"));
local center = (left + right) * 0.5;
foreach (side in ["L", "R"]) {
    local first = player.LookupAttachment("qa_" + side + "_little_base");
    local second = player.LookupAttachment("qa_" + side + "_little_mid");
    if (first > 0 && second > 0) {
        local length = (player.GetAttachmentOrigin(second) - player.GetAttachmentOrigin(first)).Length();
        printl(format("CLAUDE_GRIP_LENGTH %s %.5f", side, length));
    }
}
local camera = Entities.FindByName(null, "claude_hand_camera");
if (camera == null) {
    camera = SpawnEntityFromTable("point_viewcontrol", {
        targetname = "claude_hand_camera",
        spawnflags = 8,
        wait = 15
    });
}
if (camera != null) {
    camera.SetOrigin(center + Vector(-18.0, -30.0, 5.0));
    camera.SetAngles(QAngle(8.1, 59.0, 0.0));
    printl(format("CLAUDE_GRIP_CAMERA %.2f %.2f %.2f", center.x, center.y, center.z));
}
