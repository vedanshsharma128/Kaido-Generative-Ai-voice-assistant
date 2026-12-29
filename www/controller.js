$(document).ready(function () {



    // Display Speak Message
    eel.expose(DisplayMessage)
    function DisplayMessage(message) {

        $(".siri-message li:first").text(message);
        $('.siri-message').textillate('start');

    }

    // Display hood
    eel.expose(ShowHood)
    function ShowHood() {
        $("#Oval").attr("hidden", false);
        $("#SiriWave").attr("hidden", true);
    }

    // Messages are added as text, never as HTML: they come from the user and the model.
    function addBubble(message, side, bubbleClass) {
        if (message.trim() === "") return;

        var row = document.createElement("div");
        row.className = "row mb-4 justify-content-" + side;
        var wrapper = document.createElement("div");
        wrapper.className = "width-size";
        var bubble = document.createElement("div");
        bubble.className = bubbleClass;
        bubble.textContent = message;
        wrapper.appendChild(bubble);
        row.appendChild(wrapper);

        var chatBox = document.getElementById("chat-canvas-body");
        chatBox.appendChild(row);
        // Scroll to the bottom of the chat box
        chatBox.scrollTop = chatBox.scrollHeight;
    }

    eel.expose(senderText)
    function senderText(message) {
        addBubble(message, "end", "sender_message");
    }

    eel.expose(receiverText)
    function receiverText(message) {
        addBubble(message, "start", "receiver_message");
    }

    
    // Hide Start Page and display blob
    eel.expose(hideStart)
    function hideStart() {
        $("#Start").attr("hidden", true);
        $("#Oval").attr("hidden", false);
    }


});