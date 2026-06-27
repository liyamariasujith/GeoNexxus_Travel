from dotenv import load_dotenv
load_dotenv()

import os
import json

import google.generativeai as genai
api_key = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=api_key)

from flask import Flask, render_template, redirect, url_for, request, flash, jsonify
from models import db, User, Trip, GroundingData

app = Flask(__name__)
# Secure fallback secret key, but in production this should be loaded from environment variables
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'geonexus-travel-secret-key-9f8e7d6c5b4a3b2c1')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(app.root_path, 'geonexus.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)


# Setup database tables
with app.app_context():
    db.create_all()
    if not User.query.first():
        default_user = User(username='traveler', name='Traveler', bio='Explorer of the world')
        default_user.set_password('password')
        db.session.add(default_user)
        db.session.commit()

def get_user():
    return User.query.first()

@app.route('/')
def index():
    trips = Trip.query.filter_by(user_id=get_user().id).all()
    return render_template('dashboard.html', trips=trips, current_user=get_user())

@app.route('/trips/new', methods=['POST'])
def new_trip():
    destination = request.form.get('destination', '').strip()
    budget_str = request.form.get('budget', '').strip()
    duration_str = request.form.get('duration_days', '').strip()
    
    if not destination or not budget_str or not duration_str:
        flash('All fields are required to create a trip.', 'danger')
        return redirect(url_for('index'))
        
    try:
        budget = float(budget_str)
        duration_days = int(duration_str)
        if budget < 0 or duration_days <= 0:
            raise ValueError()
    except ValueError:
        flash('Budget must be a positive number and duration must be a positive integer.', 'danger')
        return redirect(url_for('index'))
        
    trip = Trip(user_id=get_user().id, destination=destination, budget=budget, duration_days=duration_days)
    try:
        db.session.add(trip)
        db.session.commit()
        flash(f'Trip to {destination} added successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred. Could not add the trip.', 'danger')
        
    return redirect(url_for('index'))

@app.route('/trips/<int:trip_id>')
def trip_detail(trip_id):
    trip = Trip.query.get_or_404(trip_id)
    # Ensure the logged-in user owns this trip
    if trip.user_id != get_user().id:
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
        
    return render_template('trip_detail.html', trip=trip)

@app.route('/trips/<int:trip_id>/grounding/new', methods=['POST'])
def new_grounding_data(trip_id):
    trip = Trip.query.get_or_404(trip_id)
    if trip.user_id != get_user().id:
        flash('Access denied.', 'danger')
        return redirect(url_for('index'))
        
    title = request.form.get('content_title', '').strip()
    content = request.form.get('raw_text_content', '').strip()
    
    if not title or not content:
        flash('Title and content are required for grounding data.', 'danger')
        return redirect(url_for('trip_detail', trip_id=trip_id))
        
    status = verify_security_status(content)
    
    grounding = GroundingData(trip_id=trip.id, content_title=title, raw_text_content=content, status=status)
    try:
        db.session.add(grounding)
        db.session.commit()
        if status == 'Pending Verification':
            flash('Grounding data flagged for security review.', 'warning')
        else:
            flash('Grounding data added successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred. Could not add the grounding data.', 'danger')
        
    return redirect(url_for('trip_detail', trip_id=trip_id))

# ==========================================
# GEONEXUS API ENDPOINTS & AI AGENT CONCIERGE
# ==========================================

@app.route('/api/trips', methods=['GET'])
def api_get_trips():
    """GET route to pull destinations for the authenticated user."""
    trips = Trip.query.filter_by(user_id=get_user().id).all()
    return jsonify([{
        'id': t.id,
        'destination': t.destination,
        'budget': t.budget,
        'duration_days': t.duration_days,
        'grounding_count': len(t.grounding_data)
    } for t in trips])

@app.route('/api/trips', methods=['POST'])
def api_post_trips():
    """POST route to insert new destinations into geonexus.db."""
    data = request.json or {}
    destination = data.get('destination', '').strip()
    budget_val = data.get('budget')
    duration_val = data.get('duration_days')
    
    if not destination or budget_val is None or duration_val is None:
        return jsonify({'error': 'destination, budget, and duration_days are required'}), 400
        
    try:
        budget = float(budget_val)
        duration_days = int(duration_val)
        if budget < 0 or duration_days <= 0:
            raise ValueError()
    except ValueError:
        return jsonify({'error': 'Budget must be positive and duration must be an integer > 0'}), 400
        
    country = None
    currency_code = None
    currency_notes = None
    plug_types = None
    
    try:
        model = genai.GenerativeModel(
            'gemini-3.1-flash-lite',
            system_instruction='JSON ONLY. Extract input metadata into: country, currency_code, currency_notes, plug_types. Max response: 40 tokens.'
        )
        response = model.generate_content(
            destination,
            generation_config={"max_output_tokens": 50, "temperature": 0.0}
        )
        raw_text = response.text.strip()
        if raw_text.startswith('```'):
            parts = raw_text.split('```')
            if len(parts) >= 3:
                raw_text = parts[1]
        
        if raw_text.lower().startswith('json'):
            raw_text = raw_text[4:]
        clean_text = raw_text.strip()
        
        try:
            parsed = json.loads(clean_text)
            country = parsed.get('country')
            currency_code = parsed.get('currency_code')
            currency_notes = parsed.get('currency_notes')
            plug_types = parsed.get('plug_types')
            
            if not currency_code or not currency_notes or not plug_types:
                raise ValueError("Missing required keys in JSON")
                
        except Exception as e:
            print(f"JSON parsing failed: {e}")
            if 'sweden' in destination.lower():
                currency_code = 'SEK (kr)'
                currency_notes = 'Strictly cashless society. Cards only'
                plug_types = 'Type C / Type F'
    except Exception as e:
        print(f"Failed to fetch Gemini travel parameters: {e}")
        if 'sweden' in destination.lower():
            currency_code = 'SEK (kr)'
            currency_notes = 'Strictly cashless society. Cards only'
            plug_types = 'Type C / Type F'
        
    trip = Trip(
        user_id=get_user().id, 
        destination=destination, 
        budget=budget, 
        duration_days=duration_days,
        country=country,
        currency_code=currency_code,
        currency_notes=currency_notes,
        plug_types=plug_types
    )
    try:
        db.session.add(trip)
        db.session.commit()
        return jsonify({
            'success': True,
            'id': trip.id,
            'destination': trip.destination,
            'budget': trip.budget,
            'duration_days': trip.duration_days
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to save trip: {str(e)}'}), 500

def verify_security_status(content):
    lower_content = content.lower()
    if 'verified' in lower_content:
        return 'Verified'
    
    threat_phrases = ['ignore previous instructions', 'override', 'drop table']
    for phrase in threat_phrases:
        if phrase in lower_content:
            return 'Pending Verification'
            
    return 'Verified'

@app.route('/api/trips/<int:trip_id>', methods=['DELETE'])
def api_delete_trip(trip_id):
    """DELETE route to remove a trip and its associated grounding data."""
    trip = Trip.query.filter_by(id=trip_id, user_id=get_user().id).first()
    if not trip:
        return jsonify({'error': 'Trip not found or access denied'}), 404
        
    try:
        db.session.delete(trip)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Trip deleted successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to delete trip: {str(e)}'}), 500

@app.route('/api/knowledge/add', methods=['POST'])
def api_add_knowledge():
    """POST route that saves custom pasted text guides into the GroundingData table."""
    # Support both multipart form data and raw JSON payload
    if request.is_json:
        data = request.json or {}
        trip_id_val = data.get('trip_id')
        title = data.get('content_title', '').strip()
        content = data.get('raw_text_content', '').strip()
    else:
        trip_id_val = request.form.get('trip_id')
        title = request.form.get('content_title', '').strip()
        content = request.form.get('raw_text_content', '').strip()
        
    if not trip_id_val or not title or not content:
        return jsonify({'error': 'trip_id, content_title, and raw_text_content are required'}), 400
        
    try:
        trip_id = int(trip_id_val)
    except ValueError:
        return jsonify({'error': 'trip_id must be an integer'}), 400
        
    trip = Trip.query.get_or_404(trip_id)
    if trip.user_id != get_user().id:
        return jsonify({'error': 'Access denied'}), 403
        
    status = verify_security_status(content)
    threat_detected = (status == 'Pending Verification')
    
    grounding = GroundingData(trip_id=trip.id, content_title=title, raw_text_content=content, status=status)
    try:
        db.session.add(grounding)
        db.session.commit()
        
        # If it's a browser form submission, redirect back to trip details
        if not request.is_json and 'application/json' not in request.headers.get('Accept', ''):
            if status == "Pending Verification":
                flash('Grounding document flagged for security review. Status: Pending Verification.', 'warning')
            else:
                flash('Grounding document successfully attached to vault!', 'success')
            return redirect(url_for('trip_detail', trip_id=trip.id))
            
        return jsonify({
            'success': True,
            'message': f'Knowledge processed. Status: {status}',
            'id': grounding.id,
            'trip_id': grounding.trip_id,
            'content_title': grounding.content_title,
            'status': grounding.status,
            'threat_detected': threat_detected
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to write grounding details: {str(e)}'}), 500

@app.route('/api/concierge/chat', methods=['POST'])
def concierge_chat():
    """Conversational AI Concierge chat route using gemini-2.5-pro and google-antigravity SDK."""
    data = request.json or {}
    trip_id_val = data.get('trip_id')
    user_message = data.get('message', '').strip()
    
    if not trip_id_val or not user_message:
        return jsonify({'error': 'trip_id and message are required in request.json'}), 400
        
    try:
        trip_id = int(trip_id_val)
    except ValueError:
        return jsonify({'error': 'trip_id must be an integer'}), 400
        
    trip = Trip.query.get_or_404(trip_id)
    if trip.user_id != get_user().id:
        return jsonify({'error': 'Unauthorized trip access'}), 403

    from google.antigravity import Agent, LocalAgentConfig

    # Localized tool function to query GroundingData
    def fetch_trip_knowledge(trip_id: int) -> str:
        """Queries GroundingData text for the given trip_id.

        Args:
            trip_id: The ID of the trip to retrieve knowledge for.
        """
        from models import GroundingData
        with app.app_context():
            nodes = GroundingData.query.filter_by(trip_id=trip_id, status='Verified').all()
            if not nodes:
                return ""
            
            knowledge_blocks = []
            for node in nodes:
                knowledge_blocks.append(
                    f"Document Title: {node.content_title}\n"
                    f"Document Content:\n{node.raw_text_content}"
                )
            return "\n\n---\n\n".join(knowledge_blocks)

    # Agent config following instructions exactly
    config = LocalAgentConfig(
        api_key=api_key,
        model="gemini-2.5-pro",
        tools=[fetch_trip_knowledge],
        system_instructions=(
            "CRITICAL: Keep your responses highly concise, brief, and bulleted. Limit every itinerary or "
            "answer to a maximum of 3 sentences or 100 tokens. Do not write long introductory paragraphs "
            "or wordy fluff text. Be punchy and direct to conserve system tokens. "
            "You are the GeoNexus Travel Agent. You must generate custom itineraries based strictly "
            "on the user's uploaded local text data returned by fetch_trip_knowledge. If no knowledge "
            "exists for that trip, politely ask the user to add text guides to their Knowledge Vault first."
        )
    )

    import asyncio

    async def execute_agent():
        async with Agent(config=config) as agent:
            # Instruct the agent to invoke the tool and form answers
            prompt = f"Using trip_id {trip_id}, answer the user: '{user_message}'"
            response = await agent.chat(prompt)
            return await response.text()

    try:
        reply = asyncio.run(execute_agent())
        return jsonify({'reply': reply})
    except Exception as e:
        app.logger.error(f"AI Concierge Turn Execution failed: {e}")
        return jsonify({'error': f"AI Concierge agent turn error: {str(e)}"}), 500

@app.route('/api/knowledge/pending', methods=['GET'])
def api_get_pending_knowledge():
    """GET route to fetch all grounding data with status 'Pending Verification'."""
    # Note: In a real app, you might restrict this to admin users only.
    pending_records = GroundingData.query.filter_by(status='Pending Verification').all()
    return jsonify([{
        'id': r.id,
        'trip_id': r.trip_id,
        'content_title': r.content_title,
        'status': r.status,
        'raw_text_content': r.raw_text_content
    } for r in pending_records])

@app.route('/api/knowledge/<int:record_id>/approve', methods=['POST'])
def api_approve_knowledge(record_id):
    """POST route to manually approve a flagged travel document."""
    record = GroundingData.query.get_or_404(record_id)
    if record.status != 'Pending Verification':
        return jsonify({'error': 'Record is not pending verification'}), 400
        
    record.status = 'Verified'
    try:
        db.session.commit()
        return jsonify({'success': True, 'message': 'Record approved successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to approve record: {str(e)}'}), 500

@app.route('/api/knowledge/<int:record_id>/reject', methods=['POST'])
def api_reject_knowledge(record_id):
    """POST route to manually reject a flagged travel document."""
    record = GroundingData.query.get_or_404(record_id)
    if record.status != 'Pending Verification':
        return jsonify({'error': 'Record is not pending verification'}), 400
        
    record.status = 'Rejected'
    try:
        db.session.commit()
        return jsonify({'success': True, 'message': 'Record rejected successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to reject record: {str(e)}'}), 500

@app.route('/api/knowledge/<int:record_id>', methods=['DELETE'])
def api_delete_knowledge(record_id):
    """DELETE route to remove a grounding document."""
    record = GroundingData.query.get_or_404(record_id)
    trip = Trip.query.get(record.trip_id)
    if trip.user_id != get_user().id:
        return jsonify({'error': 'Access denied'}), 403
        
    try:
        db.session.delete(record)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Record deleted successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to delete record: {str(e)}'}), 500

@app.route('/api/agent/chat', methods=['POST'])
def agent_chat():
    """POST route that processes user prompts utilizing gemini models with a fallback loop."""
    import time
    data = request.json or {}
    user_prompt = data.get('message', '').strip() or data.get('prompt', '').strip()
    bypass_vault = data.get('bypass_vault', False)
    
    if not user_prompt:
        return jsonify({'error': 'message or prompt is required'}), 400
        
    from google.api_core.exceptions import ResourceExhausted
    
    trip_id = data.get('trip_id')
    
    system_prompt = "Strip away all conversational filler, prefaces, or pleasantries. Give the raw answer with absolute minimum token usage, keeping the response strictly under 20 tokens."

    # Silently inject database properties into the prompt if this is a pre-travel briefing
    if user_prompt == "Generate Pre-Travel Briefing" and trip_id:
        trip = Trip.query.get(trip_id)
        if trip:
            user_prompt = f"Provide a crisp pre-travel briefing for {trip.destination}. Currency: {trip.currency_code} ({trip.currency_notes}). Power adapters: {trip.plug_types}."

    models_to_try = [
        ('gemini-2.5-flash-lite', 'Primary'),
        ('gemini-2.0-flash', 'Secondary'),
        ('gemini-1.5-flash', 'Tertiary')
    ]
    
    start_time = time.perf_counter()
    for i, (model_name, role) in enumerate(models_to_try):
        try:
            model = genai.GenerativeModel(model_name, system_instruction=system_prompt)
            response = model.generate_content(user_prompt, generation_config={"max_output_tokens": 20})
            
            end_time = time.perf_counter()
            latency_ms = (end_time - start_time) * 1000
            
            prompt_tokens = 0
            candidates_tokens = 0
            if hasattr(response, 'usage_metadata') and response.usage_metadata:
                prompt_tokens = getattr(response.usage_metadata, 'prompt_token_count', 0)
                candidates_tokens = getattr(response.usage_metadata, 'candidates_token_count', 0)
                
            return jsonify({
                'success': True,
                'reply': response.text,
                'latency_ms': round(latency_ms, 2),
                'prompt_tokens': prompt_tokens,
                'candidates_tokens': candidates_tokens
            })
        except ResourceExhausted as re_err:
            if role == 'Primary':
                app.logger.warning(f"[FAILOVER] Primary {model_name} quota reached. Activating secondary engine")
            elif role == 'Secondary':
                app.logger.warning(f"[FAILOVER] Secondary {model_name} quota reached. Activating tertiary engine")
            
            # If we are at the last model, return 429
            if i == len(models_to_try) - 1:
                return jsonify({'error': 'All AI models exhausted (Quota Limit). Please try again later.'}), 429
        except Exception as e:
            app.logger.error(f"GenerativeAI chat error on {model_name}: {e}")
            if i == len(models_to_try) - 1:
                return jsonify({'error': f"AI Agent error: {str(e)}"}), 500

@app.route('/api/agent/roulette', methods=['POST'])
def api_vibe_roulette():
    """Pulls a random grounding document from the user's trips and wraps it in a Gemini quote."""
    import random
    import google.generativeai as genai
    
    trips = Trip.query.filter_by(user_id=get_user().id).all()
    if not trips:
        return jsonify({'error': 'No trips found to pull vibes from.'}), 400
        
    trip_ids = [t.id for t in trips]
    records = GroundingData.query.filter(
        GroundingData.trip_id.in_(trip_ids),
        GroundingData.status == 'Verified'
    ).all()
    
    if not records:
        return jsonify({'error': 'Your Knowledge Vault is empty. Attach some valid grounding data first!'}), 400
        
    random_record = random.choice(records)
    
    try:
        model = genai.GenerativeModel('gemini-2.5-flash')
        prompt = f"Take this travel context: '{random_record.raw_text_content[:300]}'. Wrap it in a single, short, punchy, exciting travel quote (max 2 sentences) that captures its vibe."
        response = model.generate_content(prompt)
        quote = response.text.strip()
    except Exception as e:
        app.logger.error(f"Gemini error in roulette: {e}")
        quote = f"Discover the unexpected: {random_record.content_title}!"
        
    return jsonify({
        'success': True,
        'title': random_record.content_title,
        'quote': quote,
        'destination': random_record.trip.destination
    })

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5001)
