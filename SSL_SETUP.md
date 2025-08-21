# SSL Certificate Setup for HTTPS

## Development Environment

This project uses self-signed SSL certificates for HTTPS development. This is required for mobile camera access as browsers require HTTPS for the `getUserMedia` API.

## Expected SSL Certificate Warnings

When accessing the application via HTTPS with self-signed certificates, you will see browser warnings:

- **Chrome/Edge**: "Your connection is not private" (NET::ERR_CERT_AUTHORITY_INVALID)
- **Firefox**: "Warning: Potential Security Risk Ahead"
- **Safari**: "This Connection Is Not Private"

## How to Proceed

### Desktop Browsers
1. Click "Advanced" or "Show Details"
2. Click "Proceed to localhost (unsafe)" or "Accept the Risk and Continue"
3. The application will load normally

### Mobile Devices
1. Navigate to the HTTPS URL
2. Accept the security warning
3. Grant camera permissions when prompted
4. The camera should now work properly

## Production Deployment

For production, replace the self-signed certificates with proper SSL certificates from a trusted Certificate Authority (CA) such as:

- Let's Encrypt (free)
- DigiCert
- Comodo
- GoDaddy

## Certificate Files

The SSL certificates are located in:
- `ssl/cert.pem` - SSL certificate
- `ssl/key.pem` - Private key

These files are automatically generated when running `./start.sh dev-https` for the first time.

## Troubleshooting

If you encounter issues:

1. **Certificate not found**: Run `./start.sh setup-ssl` to generate certificates
2. **Permission denied**: Ensure the `ssl/` directory has proper permissions
3. **Port conflicts**: The HTTPS server runs on port 8000 by default

## Security Note

⚠️ **Important**: Self-signed certificates should ONLY be used for development. Never use them in production as they provide no protection against man-in-the-middle attacks.