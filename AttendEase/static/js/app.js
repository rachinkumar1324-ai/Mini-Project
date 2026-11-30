/**
 * app.js - Client-Side JavaScript for AttendEase.
 *
 * Project: AttendEase – Student Attendance System
 * Student: Rachin Manoj Singh (MCA - Sem I)
 *
 * Purpose:
 *   Enhances teacher productivity on the "Mark Attendance" page.
 *   Provides two one-click convenience buttons:
 *     1. "Mark All Present" - automatically selects 'Present' (P) for every student.
 *     2. "Mark All Absent"  - automatically selects 'Absent' (A) for every student.
 */

// Wait for the HTML document to fully load before running JavaScript
document.addEventListener("DOMContentLoaded", function () {
  // Find the button elements on the page by their HTML IDs
  const presentButton = document.getElementById("mark-all-present");
  const absentButton = document.getElementById("mark-all-absent");

  /**
   * Helper function: Selects all radio buttons matching the given value ('P' or 'A').
   * @param {string} statusValue - Either 'P' for Present or 'A' for Absent.
   */
  function markAll(statusValue) {
    // Select all radio inputs having value equal to statusValue
    const radioInputs = document.querySelectorAll('input[type="radio"][value="' + statusValue + '"]');
    
    // Loop through each matching radio button and check it
    radioInputs.forEach(function (radioElement) {
      radioElement.checked = true;
    });
  }

  // Attach click event listeners if buttons exist on the current page
  if (presentButton) {
    presentButton.addEventListener("click", function () {
      markAll("P");
    });
  }

  if (absentButton) {
    absentButton.addEventListener("click", function () {
      markAll("A");
    });
  }
});
