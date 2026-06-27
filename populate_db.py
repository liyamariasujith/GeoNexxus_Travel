from app import app, get_user
from models import db, Trip, GroundingData

def populate():
    with app.app_context():
        user = get_user()
        if not user:
            print("No user found. Please ensure the app is initialized.")
            return

        print("Populating dummy data...")
        
        # Define trips
        trips_data = [
            {
                'destination': 'Japan',
                'budget': 3500.00,
                'duration_days': 14,
                'currency_code': 'JPY (¥)',
                'currency_notes': 'Cash is still widely used in smaller establishments. Carry enough yen.',
                'plug_types': 'Type A / Type B',
                'grounding': [
                    {
                        'title': 'JR Pass Rules',
                        'content': 'The Japan Rail Pass allows unlimited travel on JR lines, including most Shinkansen bullet trains. It must be purchased outside of Japan before arrival.'
                    },
                    {
                        'title': 'Kyoto Itinerary Notes',
                        'content': 'Fushimi Inari Shrine is open 24/7. Best visited early morning (before 7 AM) to avoid massive crowds. Arashiyama Bamboo Grove is similar.'
                    }
                ]
            },
            {
                'destination': 'Italy',
                'budget': 2800.00,
                'duration_days': 10,
                'currency_code': 'EUR (€)',
                'currency_notes': 'Credit cards accepted everywhere, but keep coins for small purchases or tips.',
                'plug_types': 'Type C / Type F / Type L',
                'grounding': [
                    {
                        'title': 'Vatican Dress Code',
                        'content': 'Shoulders and knees must be covered. No shorts, short skirts, or sleeveless tops allowed inside St. Peter\'s Basilica or the Vatican Museums.'
                    },
                    {
                        'title': 'Colosseum Tour Details',
                        'content': 'Underground access requires a special guided tour booked weeks in advance. Standard entry covers the arena floor and upper tiers.'
                    }
                ]
            },
            {
                'destination': 'Australia',
                'budget': 4500.00,
                'duration_days': 21,
                'currency_code': 'AUD ($)',
                'currency_notes': 'Highly cashless society. Contactless payments are king.',
                'plug_types': 'Type I',
                'grounding': [
                    {
                        'title': 'Great Barrier Reef Safety',
                        'content': 'Stinger season in North Queensland runs from November to May. Wearing a full-body stinger suit in the water is mandatory during these months.'
                    }
                ]
            }
        ]

        for trip_info in trips_data:
            # Check if trip already exists
            existing = Trip.query.filter_by(user_id=user.id, destination=trip_info['destination']).first()
            if not existing:
                trip = Trip(
                    user_id=user.id,
                    destination=trip_info['destination'],
                    budget=trip_info['budget'],
                    duration_days=trip_info['duration_days'],
                    currency_code=trip_info['currency_code'],
                    currency_notes=trip_info['currency_notes'],
                    plug_types=trip_info['plug_types']
                )
                db.session.add(trip)
                db.session.commit() # commit to get trip id
                
                # Add grounding data
                for g in trip_info['grounding']:
                    gd = GroundingData(
                        trip_id=trip.id,
                        content_title=g['title'],
                        raw_text_content=g['content'],
                        status='Verified'
                    )
                    db.session.add(gd)
                db.session.commit()
                print(f"Added trip: {trip.destination} with grounding data.")
            else:
                print(f"Trip to {trip_info['destination']} already exists.")

if __name__ == '__main__':
    populate()
