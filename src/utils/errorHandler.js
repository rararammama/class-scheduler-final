// src/utils/errorHandler.js
export class SchedulerErrorHandler {
  static handleApiError(error, userMessage = null) {
    console.error('API Error:', error);
    
    // Extract meaningful error message
    let message = userMessage || 'An unexpected error occurred';
    
    if (error?.data?.detail) {
      message = error.data.detail;
    } else if (error?.data?.message) {
      message = error.data.message;
    } else if (error?.error?.message) {
      message = error.error.message;
    } else if (typeof error === 'string') {
      message = error;
    }
    
    // Show user-friendly alert
    alert(`Error: ${message}`);
    
    return message;
  }

  static handleNetworkError(error) {
    console.error('Network Error:', error);
    alert('Network error: Please check your connection and try again.');
  }

  static handleValidationError(errors) {
    if (Array.isArray(errors)) {
      const errorMessages = errors.map(error => error.message).join('\n');
      alert(`Validation errors:\n${errorMessages}`);
    } else if (typeof errors === 'string') {
      alert(`Validation error: ${errors}`);
    } else {
      alert('Validation failed. Please check your input.');
    }
  }
}

export default SchedulerErrorHandler;