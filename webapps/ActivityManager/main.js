const stringMap = {
    "albedo": "Альбедо",
    "alhaitham": "Аль-Хайтам",
    "arlecchino": "Арлекино",
    "ajaw": "Ахав",
    "ayaka": "Аяка",
    "ayato": "Аято",
    "baizhu": "Бай Чжу",
    "barbara": "Барбара",
    "bennett": "Беннет",
    "beidou": "Бэй Доу",
    "varesa": "Вареса",
    "venti": "Венти",
    "ganyu": "Гань Юй",
    "gorou": "Горо",
    "jean": "Джинн",
    "diluc": "Дилюк",
    "diona": "Диона",
    "dori": "Дори",
    "dottore": "Дотторе",  
    "dehya": "Дэхья",
    "yelan": "Е Лань",
    "yoimiya": "Ёимия",
    "iansan": "Иансан",
    "itto": "Итто",
    "aether": "Итэр",
    "ifa": "Ифа",
    "kaveh": "Кавех",
    "kazuha": "Кадзуха",
    "gaming": "Ка Мин",
    "candace": "Кандакия",
    "kachina": "Качина",
    "kinich": "Кинич",
    "kirara": "Кирара",
    "klee": "Кли",
    "clorinde": "Клоринда",
    "kokomi": "Кокоми",
    "collei": "Коллеи",
    "kaeya": "Кэйа",
    "keqing": "Кэ Цин",
    "layla": "Лайла",
    "lanyan": "Лань Янь",
    "lisa": "Лиза",
    "lynette": "Линетт",
    "lyney": "Лини",
    "lumine": "Люмин",
    "mavuika": "Мавуика",
    "mizuki": "Мидзуки",
    "mika": "Мика",
    "mona": "Мона",
    "mualani": "Муалани",
    "navia": "Навия",
    "nahida": "Нахида",
    "neuvillette": "Нёвиллет",
    "nilou": "Нилу",
    "ningguang": "Нингуан",
    "noelle": "Ноэлль",
    "oz": "Оз",
    "ororon": "Оророн",
    "paimon": "Паймон",
    "raiden": "Райдэн",
    "wriothesley": "Ризли",
    "rosaria": "Розария",
    "razor": "Рэйзор",
    "cyno": "Сайно",
    "kujousara": "Сара",
    "sucrose": "Сахароза",
    "sayu": "Саю",
    "sethos": "Сетос",
    "sigewinne": "Сиджвин",
    "shinobu": "Синобу",
    "xingqiu": "Син Цю",
    "xinyan": "Синь Янь",
    "citlali": "Ситлали",
    "skirk": "Скирк",   
    "wanderer": "Странник",
    "xiangling": "Сян Лин",
    "xianyun": "Сяньюнь",
    "xiao": "Сяо",
    "tartaglia": "Тарталья",
    "tighnari": "Тигнари",
    "chiori": "Тиори",
    "thoma": "Тома",
    "faruzan": "Фарузан",
    "fischl": "Фишль",
    "freminet": "Фремине",
    "furina": "Фурина",
    "hutao": "Ху Тао",
    "heizou": "Хэйдзо",
    "qiqi": "Ци Ци",
    "chasca": "Часка",
    "zhongli": "Чжун Ли",
    "chongyun": "Чун Юнь",
    "charlotte": "Шарлотта",
    "chevreuse": "Шеврёз",
    "xilonen": "Шилонен",
    "shenhe": "Шэнь Хэ",
    "aloy": "Элой",
    "amber": "Эмбер",
    "emilie": "Эмилия",
    "eula": "Эола",
    "escoffier": "Эскофье",
    "yunjin": "Юнь Цзинь",
    "yanfei": "Янь Фэй",
    "yaoyao": "Яо Яо",
    "yaemiko": "Яэ Мико",
};

var got_payload_path = "";

function savePayload() {
    // got_payload_path.split('/').slice(2,4).join("/");
    
    const xhr = new XMLHttpRequest();
    xhr.onload = () => {
        if (xhr.status == 200) {
            location.reload();
        }
    };

    xhr.open("GET", `http://192.168.1.102:8000/save_payload?payload_path=${encodeURIComponent(got_payload_path.split('/').slice(2,4).join("/"))}`);
    xhr.responseType = "json";
    xhr.setRequestHeader("Accept", "application/json");
    xhr.send();
}

function deletePayload() {
    // got_payload_path.split('/').slice(2,4).join("/");
    
    const xhr = new XMLHttpRequest();
    xhr.onload = () => {
        if (xhr.status == 200) {
            location.reload();
        }
    };

    xhr.open("GET", `http://192.168.1.102:8000/delete_payload?payload_path=${encodeURIComponent(got_payload_path.split('/').slice(2,4).join("/"))}`);
    xhr.responseType = "json";
    xhr.setRequestHeader("Accept", "application/json");
    xhr.send();
}

function mapString(input) {
    return stringMap[input] || "unknown";
}

function presentPayload(from, topic, payload) {
    got_payload_path = payload[0].audio_path;
    console.log(got_payload_path);

    var header_preview = document.getElementById('preview_header_info');
    h2_topic = document.createElement("h2");
    h2_topic.innerHTML = topic;
    pre_from = document.createElement("pre");
    pre_from.innerHTML = from;
    header_preview.appendChild(h2_topic);
    header_preview.appendChild(pre_from);

    var payload_preview = document.getElementById('preview_payload');
    for (let i = 0; i < payload.length; i++) {
        ch_card = document.createElement("div");
        ch_header = document.createElement("div");
        ch_card.classList.add("character_card");
        ch_header.classList.add("character_card_header");

        ch_header_img = document.createElement("img");
        ch_header_img.classList.add("character_card_icon");
        ch_header_img.src = `actman/icons/characters/ui-avataricon-${payload[i].actor.toLowerCase()}.png`;
        ch_header_pre = document.createElement("pre");
        ch_header_pre.innerHTML = mapString(payload[i].actor.toLowerCase());
        ch_header.appendChild(ch_header_img);
        ch_header.appendChild(ch_header_pre);

        pre_phrase = document.createElement("pre");
        pre_phrase.innerHTML = payload[i].phrase;
        ch_card.appendChild(ch_header);
        ch_card.appendChild(pre_phrase);
        
        payload_preview.appendChild(ch_card);
    }
}

function loadJSON() {
    const xhr = new XMLHttpRequest();
    xhr.onload = () => {
        if (xhr.status == 200) {
            presentPayload(xhr.response.from, xhr.response.topic, xhr.response.payload);
        }
    };

    xhr.open("GET", "http://192.168.1.102:8000/get_random_payload");
    xhr.responseType = "json";
    xhr.setRequestHeader("Accept", "application/json");
    xhr.send();
}

function loadCount() {
    const xhr = new XMLHttpRequest();
    xhr.onload = () => {
        if (xhr.status == 200) {
            document.getElementById("leftover_activities").innerHTML = `Осталось: ${xhr.response}`;
        }
    };

    xhr.open("GET", "http://192.168.1.102:8000/get_payloads_count");
    xhr.setRequestHeader("Accept", "text/plain");
    xhr.send();
}

document.addEventListener("DOMContentLoaded", () => {
    loadCount();
    loadJSON(); 
});
