function addPayload() {
    let form = document.forms.addPayloadForm;

    let payload_type = form.elements.payload_type.value;
    let payload_service = form.elements.payload_service.value;
    let user = form.elements.user.value;
    let text = form.elements.text.value;
    let link = form.elements.link.value;
    let preference = form.elements.preference.value;
    let voice_model = form.elements.voice_model.value;

    if (user == "") {
        return;
    }

    let portal = document.getElementById("portal");
    portal.src = `http://localhost:8000/add_payload?payload_type=${payload_type}&payload_service=${payload_service}&user=${user}&text=${encodeURIComponent(text)}&link=${encodeURIComponent(link)}&preference=${preference}&voice_model=${voice_model}`;
}

function skipScene() {
    alert("Вроде скипнулось, сходи посмотри.");

    let portal = document.getElementById("portal");
    portal.src = `http://localhost:8000/skip_scene`;
}

function skipById() {
    let form = document.forms.skipByIdForm;
    let id = form.elements.id.value;

    if (id == "") {
        return;
    }

    let portal = document.getElementById("portal");
    portal.src = `http://localhost:8000/skip_by_id?skippable_id=${id}`;
}

function pushReadyPayload() {
    let form = document.forms.pushReadyPayloadForm;
    let id = form.elements.id.value;
    let type = form.elements.type.value;
    let target = form.elements.target.value;

    if (id == "") {
        return;
    }

    let portal = document.getElementById("portal");
    portal.src = `http://localhost:8000/push_ready_payload?payload_id=${id}&payload_type=${type}&payload_service=${target}`;
}

function removeCharacter() {
    let form = document.forms.removeCharacterForm;
    let id = form.elements.id.value;

    if (id == "") {
        return;
    }

    let portal = document.getElementById("portal");
    portal.src = `http://localhost:8000/remove_character?character_id=${id}`;
}

function removeAsu() {
    let form = document.forms.removeAsuForm;
    let id = form.elements.id.value;

    if (id == "") {
        return;
    }

    let portal = document.getElementById("portal");
    portal.src = `http://localhost:8000/remove_asu?removable_id=${id}`;
}

function toggleBotSleep() {
    alert("Если ты идешь спать, то Паймон тоже.\nЕсли ты проснулся, то Паймон тоже.");
    
    let portal = document.getElementById("portal");
    portal.src = `http://localhost:8000/toggle_bot_sleep`;
}


document.addEventListener("DOMContentLoaded", () => {
    
});
