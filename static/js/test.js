// Test Timer and Auto-submit functionality

let timeRemaining;
let timerInterval;

function startTimer(durationMinutes) {
    timeRemaining = durationMinutes * 60; // Convert to seconds
    
    updateTimerDisplay();
    
    timerInterval = setInterval(() => {
        timeRemaining--;
        updateTimerDisplay();
        
        // Change color when time is running out (last 2 minutes)
        if (timeRemaining <= 120) {
            document.getElementById('timer').classList.add('timer-warning');
        }
        
        // Auto-submit when time is up
        if (timeRemaining <= 0) {
            clearInterval(timerInterval);
            autoSubmitTest();
        }
    }, 1000);
}

function updateTimerDisplay() {
    const minutes = Math.floor(timeRemaining / 60);
    const seconds = timeRemaining % 60;
    const display = `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
    document.getElementById('time-display').textContent = display;
}

function autoSubmitTest() {
    alert('Time is up! Your test will be submitted automatically.');
    submitTest();
}

// Handle form submission
document.getElementById('test-form').addEventListener('submit', function(e) {
    e.preventDefault();
    
    if (confirm('Are you sure you want to submit the test? You cannot change your answers after submission.')) {
        clearInterval(timerInterval);
        submitTest();
    }
});

function submitTest() {
    const attemptId = document.getElementById('attempt-id').value;
    const formData = new FormData(document.getElementById('test-form'));
    
    // Convert form data to JSON
    const answers = {};
    for (let [key, value] of formData.entries()) {
        if (key.startsWith('question_')) {
            const questionId = key.replace('question_', '');
            answers[questionId] = value;
        }
    }
    
    console.log('Submitting test:', { attempt_id: attemptId, answers: answers });
    
    // Send to server
    fetch('/student/submit_test', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            attempt_id: attemptId,
            answers: answers
        })
    })
    .then(response => {
        console.log('Response status:', response.status);
        return response.json();
    })
    .then(data => {
        console.log('Response data:', data);
        if (data.success) {
            window.location.href = `/student/result/${data.attempt_id}`;
        } else {
            alert('Error submitting test: ' + (data.error || 'Unknown error'));
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('Error submitting test: ' + error.message);
    });
}

// Warn user before leaving page
window.addEventListener('beforeunload', function(e) {
    if (timeRemaining > 0) {
        e.preventDefault();
        e.returnValue = 'Your test is in progress. Are you sure you want to leave?';
        return e.returnValue;
    }
});
