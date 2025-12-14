import React, { useState, useRef, useEffect } from 'react';
import { FiSend, FiPaperclip, FiSettings } from 'react-icons/fi';
import ReactMarkdown from 'react-markdown';
import '../styles/ChatInterface.css';

const ChatInterface = ({ messages, onSendMessage, onFileUpload, isLoading, onOpenSettings }) => {
  const [input, setInput] = useState('');
  const fileInputRef = useRef(null);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (input.trim() && !isLoading) {
      onSendMessage(input);
      setInput('');
    }
  };

  const handleFileSelect = async (e) => {
    const file = e.target.files[0];
    if (file) {
      await onFileUpload(file);
      // Don't send automatic message here - it will be handled by the modal
    }
    // Reset the input value to allow uploading the same file again
    e.target.value = '';
  };

  return (
    <div className="chat-interface">
      <div className="messages-container">
        {messages.map((message, index) => (
          <div key={index} className={`message ${message.role}`}>
            <div className="message-role">{message.role}</div>
            <div className="message-content">
              <ReactMarkdown>{message.content}</ReactMarkdown>
            </div>
          </div>
        ))}
        {isLoading && (
          <div className="message assistant">
            <div className="message-role">assistant</div>
            <div className="message-content">
              <div className="typing-indicator">
                <span></span>
                <span></span>
                <span></span>
              </div>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div className="input-container">
        <div className="input-controls">
          <input
            type="file"
            ref={fileInputRef}
            onChange={handleFileSelect}
            accept=".txt,.pdf,.md,.csv,.xlsx,.xls"
            style={{ display: 'none' }}
          />
          
          <button
            className="control-button"
            onClick={() => fileInputRef.current?.click()}
            title="Add file"
          >
            <FiPaperclip />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="input-form">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Type your message..."
            disabled={isLoading}
            className="message-input"
          />
          <button
            type="submit"
            disabled={isLoading || !input.trim()}
            className="send-button"
          >
            <FiSend />
          </button>
        </form>
      </div>
    </div>
  );
};

export default ChatInterface;